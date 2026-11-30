from fastapi import APIRouter

from ..dependencies import CurrentUser
from ..orm.models import User
from ..schemas import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def read_current_user(user: CurrentUser) -> User:
    """Return the user who is logged in."""
    return user
