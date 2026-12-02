from collections.abc import Sequence

from fastapi import APIRouter, Depends

from ..dependencies import CurrentUser, SessionDep, require_admin
from ..orm.models import User
from ..schemas import UserOut
from ..services import list_users

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def read_current_user(user: CurrentUser) -> User:
    """Return the user who is logged in."""
    return user


@router.get("", response_model=list[UserOut], dependencies=[Depends(require_admin)])
def read_users(db: SessionDep) -> Sequence[User]:
    """Return every user. Only an agency_admin can call it."""
    return list_users(db=db)
