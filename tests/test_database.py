from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from scriptdeck.orm.models import User
from scriptdeck.schemas import UserCreate
from scriptdeck.services import register_user


def test_runs_against_the_test_database(engine: Engine) -> None:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT current_database()"))
        database_name = result.scalar_one()

    assert database_name == "scriptdeck_test"


def test_a_test_can_write_to_the_database(db: Session) -> None:
    ana = UserCreate(email="ana@example.com", password="ana-test-2026-123")
    register_user(db=db, data=ana)

    user_count = db.scalar(select(func.count()).select_from(User))

    assert user_count == 1


def test_the_next_test_starts_with_an_empty_database(db: Session) -> None:
    user_count = db.scalar(select(func.count()).select_from(User))
    assert user_count == 0
