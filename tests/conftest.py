import os
import subprocess
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from scriptdeck.config import settings


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Create one engine for the test database and dispose of it at the end."""
    test_url = settings.test_database_url

    if test_url is None:
        pytest.exit("Set TEST_DATABASE_URL in .env to run the tests")

    database_name = test_url.rsplit("/", 1)[-1]
    if not database_name.endswith("_test"):
        pytest.exit(
            f"Refusing to run the tests against {database_name}: "
            "the test database name must end with _test"
        )

    subprocess.run(
        ["alembic", "upgrade", "head"],
        env={**os.environ, "DATABASE_URL": test_url},
        check=True,
    )

    engine = create_engine(test_url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """Give each test a session whose changes are rolled back at the end."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")

    yield session

    session.close()
    transaction.rollback()
    connection.close()
