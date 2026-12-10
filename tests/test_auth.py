import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from scriptdeck import services


def test_register_creates_a_user(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={"email": "carla@example.com", "password": "carla-test-2026-123"},
    )

    assert response.status_code == 201
    assert response.json()["email"] == "carla@example.com"


def test_me_returns_the_logged_in_user(
    client: TestClient, ana_headers: dict[str, str]
) -> None:
    response = client.get("/users/me", headers=ana_headers)

    assert response.status_code == 200
    assert response.json()["email"] == "ana@example.com"


def test_me_without_a_token_returns_401(client: TestClient) -> None:
    response = client.get("/users/me")

    assert response.status_code == 401


def test_an_admin_can_list_users(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    response = client.get("/users", headers=admin_headers)

    assert response.status_code == 200


def test_a_creator_cannot_list_users(
    client: TestClient, ana_headers: dict[str, str]
) -> None:
    response = client.get("/users", headers=ana_headers)

    assert response.status_code == 403


def test_login_returns_a_token(client: TestClient) -> None:
    register_response = client.post(
        "/auth/register",
        json={"email": "carla@example.com", "password": "carla-test-2026-123"},
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/auth/token",
        data={"username": "carla@example.com", "password": "carla-test-2026-123"},
    )
    assert login_response.status_code == 200
    assert "access_token" in login_response.json()


def test_login_with_a_wrong_password_returns_401(client: TestClient) -> None:
    register_response = client.post(
        "/auth/register",
        json={"email": "carla@example.com", "password": "carla-test-2026-123"},
    )

    assert register_response.status_code == 201

    login_response = client.post(
        "/auth/token",
        data={"username": "carla@example.com", "password": "carla-test-2026-12345"},
    )

    assert login_response.status_code == 401


def test_registering_the_same_email_twice_returns_409(client: TestClient) -> None:
    first_response = client.post(
        "/auth/register",
        json={"email": "carla@example.com", "password": "carla-test-2026-123"},
    )

    assert first_response.status_code == 201

    second_response = client.post(
        "/auth/register",
        json={"email": "carla@example.com", "password": "carla-test-2026-123"},
    )

    assert second_response.status_code == 409


def test_a_race_on_the_same_email_returns_409(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def email_never_found(db: Session, email: str) -> None:
        return None

    monkeypatch.setattr(services, "_get_user_by_email", email_never_found)

    carla = {"email": "carla@example.com", "password": "carla-test-2026-123"}

    first_response = client.post("/auth/register", json=carla)
    assert first_response.status_code == 201

    second_response = client.post("/auth/register", json=carla)
    assert second_response.status_code == 409
