import os
import subprocess
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from scriptdeck.api import app
from scriptdeck.config import settings
from scriptdeck.orm.session import get_db
from scriptdeck.schemas import UserCreate
from scriptdeck.security import create_access_token
from scriptdeck.services import promote_to_admin, register_user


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


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    """Give each test an HTTP client whose requests use the test session."""

    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def ana_headers(db: Session) -> dict[str, str]:
    """Register Ana as a creator and return her Authorization header."""
    data = UserCreate(email="ana@example.com", password="ana-test-2026-123")
    ana = register_user(db=db, data=data)
    token = create_access_token(user_id=ana.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def beto_headers(db: Session) -> dict[str, str]:
    """Register Beto as a creator and return his Authorization header."""
    data = UserCreate(email="beto@example.com", password="beto-test-2026-123")
    beto = register_user(db=db, data=data)
    token = create_access_token(user_id=beto.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(db: Session) -> dict[str, str]:
    """Register an agency_admin and return their Authorization header."""
    data = UserCreate(email="admin@example.com", password="admin-test-2026-123")
    admin = register_user(db=db, data=data)
    promote_to_admin(db=db, email=admin.email)
    token = create_access_token(user_id=admin.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def ana_creator_id(client: TestClient, ana_headers: dict[str, str]) -> int:
    """Create a creator owned by Ana through the API and return its id."""
    response = client.post(
        "/creators",
        json={"name": "Ana Fitness", "niche": "fitness"},
        headers=ana_headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def ana_script_id(
    client: TestClient, ana_headers: dict[str, str], ana_creator_id: int
) -> int:
    """Create a script owned by Ana through the API and return its id."""
    response = client.post(
        "/scripts",
        json={"title": "Rutina de piernas", "creator_id": ana_creator_id},
        headers=ana_headers,
    )
    assert response.status_code == 201
    return response.json()["id"]
