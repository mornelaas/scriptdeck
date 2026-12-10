from collections.abc import Sequence
from typing import Any

from fastapi import APIRouter, HTTPException

from ..dependencies import CurrentUser, ScriptDep, SessionDep
from ..models import ScriptStatus
from ..orm.models import Script
from ..schemas import ScriptCreate, ScriptOut, ScriptUpdate
from ..services import (
    CreatorNotFoundError,
    InvalidTransitionError,
    create_script,
    delete_script,
    list_scripts,
    replace_script,
    update_script,
)

router = APIRouter(prefix="/scripts", tags=["scripts"])
SCRIPT_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "Script not found"}
}


@router.get("", response_model=list[ScriptOut])
def read_scripts(
    db: SessionDep,
    user: CurrentUser,
    status: ScriptStatus | None = None,
    creator_id: int | None = None,
    platform: str | None = None,
) -> Sequence[Script]:
    """Return the scripts the user can see, filtered by status, creator and platform."""
    return list_scripts(
        db=db, user=user, status=status, creator_id=creator_id, platform=platform
    )


@router.get("/{script_id}", response_model=ScriptOut, responses=SCRIPT_NOT_FOUND)
def read_script(script: ScriptDep) -> Script:
    """Return a single script by its id."""
    return script


@router.post("", response_model=ScriptOut, status_code=201)
def create_a_script(script: ScriptCreate, db: SessionDep, user: CurrentUser) -> Script:
    """Create a new script. It always starts in the 'idea' status."""
    try:
        return create_script(db=db, data=script, user=user)
    except CreatorNotFoundError as error:
        raise HTTPException(status_code=422, detail="Creator not found") from error


@router.put("/{script_id}", response_model=ScriptOut, responses=SCRIPT_NOT_FOUND)
def replace_a_script(
    script: ScriptDep, data: ScriptCreate, db: SessionDep, user: CurrentUser
) -> Script:
    """Replace the whole script with the new version."""
    try:
        return replace_script(db=db, script=script, data=data, user=user)
    except CreatorNotFoundError as error:
        raise HTTPException(status_code=422, detail="Creator not found") from error


@router.patch("/{script_id}", response_model=ScriptOut, responses=SCRIPT_NOT_FOUND)
def update_a_script(
    script: ScriptDep, changes: ScriptUpdate, db: SessionDep, user: CurrentUser
) -> Script:
    """Update only the fields the client sends."""
    try:
        return update_script(db=db, script=script, changes=changes, user=user)
    except CreatorNotFoundError as error:
        raise HTTPException(status_code=422, detail="Creator not found") from error
    except InvalidTransitionError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.delete("/{script_id}", status_code=204, responses=SCRIPT_NOT_FOUND)
def delete_a_script(script: ScriptDep, db: SessionDep) -> None:
    """Delete a full script."""
    delete_script(db, script)
