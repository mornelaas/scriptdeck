import typer
from pydantic import ValidationError

from .models import ScriptStatus
from .orm.session import SessionLocal
from .schemas import ScriptCreate, ScriptUpdate
from .services import (
    CreatorNotFoundError,
    InvalidTransitionError,
    ScriptNotFoundError,
    UserNotFoundError,
    count_scripts_by_creator,
    count_scripts_by_status,
    create_script,
    delete_script,
    get_script_for_user,
    list_scripts,
    promote_to_admin,
    update_script,
)

app = typer.Typer()


@app.command()
def list_all(
    status: ScriptStatus | None = None,
    creator_id: int | None = None,
    platform: str | None = None,
) -> None:
    """List scripts, optionally filtered by status, creator and platform."""

    with SessionLocal() as db:
        # user=None: only people with access to the server can run the CLI,
        # so it acts as the local admin and sees everything.
        scripts = list_scripts(
            db=db, user=None, status=status, creator_id=creator_id, platform=platform
        )

    for script in scripts:
        print(
            f"#{script.id} title: {script.title} "
            f"status: {script.status.value} platform: {script.platform}"
        )


@app.command()
def add(
    title: str,
    creator_id: int,
    platform: str | None = None,
    hook: str | None = None,
) -> None:
    """Create a new script. It always starts in the 'idea' status."""
    try:
        data = ScriptCreate(
            title=title, platform=platform, hook=hook, creator_id=creator_id
        )
    except ValidationError as error:
        print(error)
        raise typer.Exit(code=1) from error

    with SessionLocal() as db:
        try:
            script = create_script(db=db, data=data, user=None)
        except CreatorNotFoundError as error:
            print(error)
            raise typer.Exit(code=1) from error

        print(f"Created script #{script.id}: {script.title}")


@app.command()
def update(script_id: int, status: ScriptStatus) -> None:
    """Change the status of a script, following the state machine."""
    with SessionLocal() as db:
        try:
            script = get_script_for_user(db=db, script_id=script_id, user=None)
        except ScriptNotFoundError as error:
            print(error)
            raise typer.Exit(code=1) from error

        try:
            update_script(
                db=db, script=script, changes=ScriptUpdate(status=status), user=None
            )
        except InvalidTransitionError as error:
            print(error)
            raise typer.Exit(code=1) from error

        print(f"Script #{script_id} moved to: {status.value}")


@app.command()
def delete(script_id: int) -> None:
    """Delete a script for good."""
    with SessionLocal() as db:
        try:
            script = get_script_for_user(db=db, script_id=script_id, user=None)
        except ScriptNotFoundError as error:
            print(error)
            raise typer.Exit(code=1) from error

        delete_script(db, script)
        print(f"Script #{script_id} deleted")


@app.command()
def stats() -> None:
    """Show how many scripts there are by status and by creator."""
    with SessionLocal() as db:
        count_by_status = count_scripts_by_status(db=db)
        print("Scripts by status:")
        for status, count in count_by_status.items():
            print(f"  {status.value}: {count}")

        count_by_creator = count_scripts_by_creator(db=db)
        print("Scripts by creator:")
        for creator_id, count in count_by_creator.items():
            print(f"  {creator_id}: {count}")


@app.command()
def promote_admin(email: str) -> None:
    """Promote an existing user to agency_admin."""
    with SessionLocal() as db:
        try:
            promoted = promote_to_admin(db=db, email=email)
        except UserNotFoundError as error:
            print(error)
            raise typer.Exit(code=1) from error

        if promoted:
            print(f"{email} is now agency_admin")
        else:
            print(f"{email} was already agency_admin, nothing to do")


if __name__ == "__main__":
    app()
