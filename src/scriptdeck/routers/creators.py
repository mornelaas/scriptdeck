from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter, HTTPException

from scriptdeck.models import is_valid_handle

from ..dependencies import CreatorDep, CurrentUser, SessionDep
from ..orm.models import Creator, Script
from ..schemas import CreatorCreate, CreatorOut, CreatorUpdate, ScriptOut
from ..services import create_creator, list_creators, soft_delete_creator

router = APIRouter(prefix="/creators", tags=["creators"])
CREATOR_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "Creator not found"}
}


@router.get("", response_model=list[CreatorOut])
def read_creators(
    db: SessionDep, user: CurrentUser, niche: str | None = None
) -> Sequence[Creator]:
    """Return the creators the user can see, optionally filtered by niche."""
    return list_creators(db=db, user=user, niche=niche)


@router.get(
    "/{creator_id}/scripts", response_model=list[ScriptOut], responses=CREATOR_NOT_FOUND
)
def read_creator_scripts(creator: CreatorDep) -> list[Script]:
    """Return all scripts of a creator."""
    return creator.scripts


@router.post("", response_model=CreatorOut, status_code=201)
def create_a_creator(
    creator: CreatorCreate, user: CurrentUser, db: SessionDep
) -> Creator:
    """Create a new creator owned by the user who sends the request."""
    return create_creator(db=db, data=creator, owner=user)


@router.patch(
    "/{creator_id}",
    response_model=CreatorOut,
    status_code=200,
    responses=CREATOR_NOT_FOUND,
)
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


@router.delete("/{creator_id}", status_code=204, responses=CREATOR_NOT_FOUND)
def delete_a_creator(creator: CreatorDep, db: SessionDep) -> None:
    """Soft delete a creator: it and its scripts disappear from the API."""
    soft_delete_creator(db=db, creator=creator)
