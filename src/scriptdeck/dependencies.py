from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from .models import UserRole
from .orm.models import Creator, Script, User
from .orm.session import get_db
from .security import decode_access_token

SessionDep = Annotated[Session, Depends(get_db)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")


def get_script_or_404(script_id: int, db: SessionDep) -> Script:
    """Load the script with this id, or stop the request with a 404."""
    script = db.get(Script, script_id)
    if script is None:
        raise HTTPException(status_code=404, detail="Script not found")
    return script


ScriptDep = Annotated[Script, Depends(get_script_or_404)]


def get_creator_or_404(creator_id: int, db: SessionDep) -> Creator:
    """Load the creator with this id, or stop the request with a 404."""
    creator = db.get(Creator, creator_id)
    if creator is None:
        raise HTTPException(status_code=404, detail="Creator not found")
    return creator


CreatorDep = Annotated[Creator, Depends(get_creator_or_404)]


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: SessionDep
) -> User:
    """Return the user who sent the request, or stop it with a 401."""
    credentials_error = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        user_id = decode_access_token(token)
    except InvalidTokenError as error:
        raise credentials_error from error

    user = db.get(User, user_id)
    if user is None:
        raise credentials_error

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    """Return the user if they are an agency_admin, or stop the request with a 403."""

    if user.role != UserRole.AGENCY_ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")

    return user
