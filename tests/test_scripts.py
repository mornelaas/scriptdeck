from fastapi.testclient import TestClient


def test_a_new_script_starts_as_idea(
    client: TestClient, ana_headers: dict[str, str], ana_script_id: int
) -> None:
    response = client.get(f"/scripts/{ana_script_id}", headers=ana_headers)

    assert response.status_code == 200
    assert response.json()["status"] == "idea"


def test_another_users_script_returns_404(
    client: TestClient, beto_headers: dict[str, str], ana_script_id: int
) -> None:
    response = client.get(f"/scripts/{ana_script_id}", headers=beto_headers)

    assert response.status_code == 404


def test_a_valid_status_change_is_saved(
    client: TestClient, ana_headers: dict[str, str], ana_script_id: int
) -> None:
    response = client.patch(
        f"/scripts/{ana_script_id}", json={"status": "borrador"}, headers=ana_headers
    )

    assert response.status_code == 200
    assert response.json()["status"] == "borrador"


def test_an_invalid_status_change_returns_409(
    client: TestClient, ana_headers: dict[str, str], ana_script_id: int
) -> None:
    response = client.patch(
        f"/scripts/{ana_script_id}", json={"status": "grabado"}, headers=ana_headers
    )

    assert response.status_code == 409
