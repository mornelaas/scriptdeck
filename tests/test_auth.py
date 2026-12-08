from fastapi.testclient import TestClient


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
