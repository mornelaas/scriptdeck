from fastapi.testclient import TestClient


def test_another_users_creator_returns_404(
    client: TestClient, beto_headers: dict[str, str], ana_creator_id: int
) -> None:
    response = client.get(f"/creators/{ana_creator_id}/scripts", headers=beto_headers)

    assert response.status_code == 404


def test_an_admin_sees_every_creator(
    client: TestClient, admin_headers: dict[str, str], ana_creator_id: int
) -> None:
    response = client.get("/creators", headers=admin_headers)

    assert response.status_code == 200
    assert response.json()[0]["id"] == ana_creator_id


def test_a_creator_only_lists_their_own_creators(
    client: TestClient, beto_headers: dict[str, str], ana_creator_id: int
) -> None:
    response = client.get("/creators", headers=beto_headers)

    assert response.status_code == 200
    assert response.json() == []
