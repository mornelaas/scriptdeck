from fastapi.testclient import TestClient


def test_register_creates_a_user(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={"email": "carla@example.com", "password": "carla-test-2026-123"},
    )

    assert response.status_code == 201
    assert response.json()["email"] == "carla@example.com"
