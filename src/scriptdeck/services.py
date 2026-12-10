"""Business operations for scripts, creators and users."""

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import ScriptStatus, UserRole, can_transition
from .orm.models import Creator, Script, User
from .schemas import CreatorCreate, ScriptCreate, ScriptUpdate, UserCreate
from .security import DUMMY_HASH, hash_password, verify_password


class CreatorNotFoundError(Exception):
    """Raised when a creator_id does not match any creator."""


class UserNotFoundError(Exception):
    """Raised when a user is not found."""


class InvalidTransitionError(Exception):
    """Raised when a status change breaks the script state machine."""


class EmailAlreadyRegisteredError(Exception):
    """Raised when someone tries to register an email that is already in use."""


class ScriptNotFoundError(Exception):
    """Raised when a script does not exist or the user cannot see it."""


def _owner_filter(user: User | None) -> int | None:
    """Return the owner_id the user is limited to, or None if they see everything."""
    if user is None or user.role == UserRole.AGENCY_ADMIN:
        return None
    return user.id


def _creator_visible_to(user: User | None) -> ColumnElement[bool]:
    """Return the condition a creator must meet for this user to see it."""
    condition: ColumnElement[bool] = Creator.deleted_at.is_(None)

    owner_id = _owner_filter(user)
    if owner_id is not None:
        condition = condition & (Creator.owner_id == owner_id)

    return condition


def get_script_for_user(db: Session, script_id: int, user: User | None) -> Script:
    """Return the script if the user can see it, or raise ScriptNotFoundError."""
    stmt = (
        select(Script)
        .join(Script.creator)
        .where(Script.id == script_id, _creator_visible_to(user=user))
    )
    script = db.scalar(stmt)

    if script is None:
        raise ScriptNotFoundError(f"Script {script_id} not found")

    return script


def get_creator_for_user(db: Session, creator_id: int, user: User | None) -> Creator:
    """Return the creator if the user can see it, or raise CreatorNotFoundError."""
    stmt = select(Creator).where(
        Creator.id == creator_id, _creator_visible_to(user=user)
    )
    creator = db.scalar(stmt)

    if creator is None:
        raise CreatorNotFoundError(f"Creator {creator_id} not found")

    return creator


def update_script(
    db: Session, script: Script, changes: ScriptUpdate, user: User | None
) -> Script:
    """Apply only the fields that were sent, following the business rules."""

    if changes.creator_id is not None:
        get_creator_for_user(db=db, creator_id=changes.creator_id, user=user)

    if changes.status is not None:
        allowed = can_transition(script.status, changes.status)
        if not allowed:
            raise InvalidTransitionError(
                f"Cannot move from '{script.status.value}' to '{changes.status.value}'"
            )

    sent_fields = changes.model_dump(exclude_unset=True)

    for field, value in sent_fields.items():
        setattr(script, field, value)

    db.commit()
    db.refresh(script)

    return script


def replace_script(
    db: Session, script: Script, data: ScriptCreate, user: User | None
) -> Script:
    """Replace all the fields of a script if the user can see its creator."""
    get_creator_for_user(db=db, creator_id=data.creator_id, user=user)

    for field, value in data.model_dump().items():
        setattr(script, field, value)

    db.commit()
    db.refresh(script)

    return script


def delete_script(db: Session, script: Script) -> None:
    """Delete the given script from the database."""
    db.delete(script)
    db.commit()


def create_script(db: Session, data: ScriptCreate, user: User | None) -> Script:
    """Create a script. It always starts in the 'idea' status."""
    get_creator_for_user(db=db, creator_id=data.creator_id, user=user)

    script = Script(**data.model_dump())

    db.add(script)
    db.commit()
    db.refresh(script)

    return script


def list_scripts(
    db: Session,
    user: User | None,
    status: ScriptStatus | None = None,
    creator_id: int | None = None,
    platform: str | None = None,
) -> Sequence[Script]:
    """Return the scripts the user can see, filtered by status, creator and platform."""
    stmt = select(Script).order_by(Script.id)

    stmt = stmt.join(Script.creator).where(_creator_visible_to(user=user))

    if status is not None:
        stmt = stmt.where(Script.status == status)
    if creator_id is not None:
        stmt = stmt.where(Script.creator_id == creator_id)
    if platform is not None:
        stmt = stmt.where(Script.platform == platform)

    return db.scalars(stmt).all()


def list_creators(
    db: Session, user: User | None, niche: str | None = None
) -> Sequence[Creator]:
    """Return the creators the user can see, optionally filtered by niche."""
    stmt = select(Creator).order_by(Creator.id)

    stmt = stmt.where(_creator_visible_to(user=user))

    if niche is not None:
        stmt = stmt.where(Creator.niche == niche)

    return db.scalars(stmt).all()


def count_scripts_by_status(db: Session) -> dict[ScriptStatus, int]:
    """Return how many visible scripts there are in each status."""
    stmt = (
        select(Script.status, func.count())
        .join(Script.creator)
        .where(_creator_visible_to(user=None))
        .group_by(Script.status)
        .order_by(Script.status)
    )

    counts: dict[ScriptStatus, int] = {}

    for status, count in db.execute(stmt):
        counts[status] = count

    return counts


def count_scripts_by_creator(db: Session) -> dict[int | None, int]:
    """Return how many visible scripts each creator has (None means no creator)."""
    stmt = (
        select(Script.creator_id, func.count())
        .join(Script.creator)
        .where(_creator_visible_to(user=None))
        .group_by(Script.creator_id)
        .order_by(Script.creator_id.nulls_first())
    )

    counts: dict[int | None, int] = {}

    for creator_id, count in db.execute(stmt):
        counts[creator_id] = count

    return counts


def _get_user_by_email(db: Session, email: str) -> User | None:
    """Return the user with this email, or None if there is none."""
    return db.scalar(select(User).where(User.email == email))


def register_user(db: Session, data: UserCreate) -> User:
    """Create a user with a hashed password, unless the email is already registered."""
    existing_user = _get_user_by_email(db=db, email=data.email.lower())

    if existing_user is not None:
        raise EmailAlreadyRegisteredError(
            f"This email: {existing_user.email} is already in use."
        )

    user = User(email=data.email.lower(), hashed_password=hash_password(data.password))

    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise EmailAlreadyRegisteredError(
            f"This email: {user.email} is already in use."
        ) from error
    db.refresh(user)

    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Return the user if the email and password match, or None if they don't."""
    user = _get_user_by_email(db=db, email=email.lower())

    if user is None:
        verify_password(password=password, hashed_password=DUMMY_HASH)
        return None

    if not verify_password(password=password, hashed_password=user.hashed_password):
        return None

    return user


def promote_to_admin(db: Session, email: str) -> bool:
    """Promote an existing user to admin role."""
    existing_user = _get_user_by_email(db=db, email=email.lower())

    if existing_user is None:
        raise UserNotFoundError(f"User {email} doesn't exist.")

    if existing_user.role == UserRole.AGENCY_ADMIN:
        return False

    existing_user.role = UserRole.AGENCY_ADMIN
    db.commit()

    return True


def list_users(db: Session) -> Sequence[User]:
    """Return all users."""
    stmt = select(User).order_by(User.id)

    return db.scalars(stmt).all()


def create_creator(db: Session, data: CreatorCreate, owner: User) -> Creator:
    """Create a creator. It always has an owner."""
    creator = Creator(**data.model_dump(), owner_id=owner.id)

    db.add(creator)
    db.commit()
    db.refresh(creator)

    return creator


def soft_delete_creator(db: Session, creator: Creator) -> None:
    """Soft delete the creator by stamping deleted_at with the current UTC time."""
    creator.deleted_at = datetime.now(UTC)
    db.commit()
