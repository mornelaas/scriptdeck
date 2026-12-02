from collections.abc import Sequence

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from scriptdeck.models import is_valid_handle

from ..dependencies import CreatorDep, CurrentUser, SessionDep
from ..orm.models import Creator, Script
from ..schemas import CreatorCreate, CreatorOut, CreatorUpdate, ScriptOut
from ..services import create_creator

router = APIRouter(prefix="/creators", tags=["creators"])


@router.get("", response_model=list[CreatorOut])
def read_creators(db: SessionDep, niche: str | None = None) -> Sequence[Creator]:
    """Return all creators, optionally filtered by niche."""
    stmt = select(Creator).order_by(Creator.id)
    if niche is not None:
        stmt = stmt.where(Creator.niche == niche)
    return db.scalars(stmt).all()


@router.get("/{creator_id}/scripts", response_model=list[ScriptOut])
def read_creator_scripts(creator: CreatorDep) -> list[Script]:
    """Return all scripts of a creator."""
    return creator.scripts


@router.post("", response_model=CreatorOut, status_code=201)
def create_a_creator(
    creator: CreatorCreate, user: CurrentUser, db: SessionDep
) -> Creator:
    """Create a new creator owned by the user who sends the request."""
    return create_creator(db=db, data=creator, owner=user)


@router.patch("/{creator_id}", response_model=CreatorOut, status_code=200)
def update_a_creator(
    creator: CreatorDep, changes: CreatorUpdate, db: SessionDep
) -> Creator:
    """Update only the fields the client sends."""

    if changes.handle is not None:
        if not is_valid_handle(changes.handle):
            raise HTTPException(
                status_code=422,
                detail="Handle must start with @",
            )

    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(creator, field, value)

    db.commit()
    db.refresh(creator)
    return creator
