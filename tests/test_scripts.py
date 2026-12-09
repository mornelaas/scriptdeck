import pytest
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


def test_scripts_can_be_filtered_by_status(
    client: TestClient, ana_headers: dict[str, str], ana_script_id: int
) -> None:
    idea_response = client.get(
        "/scripts", params={"status": "idea"}, headers=ana_headers
    )
    assert idea_response.status_code == 200
    assert len(idea_response.json()) == 1

    grabado_response = client.get(
        "/scripts", params={"status": "grabado"}, headers=ana_headers
    )
    assert grabado_response.status_code == 200
    assert grabado_response.json() == []


def test_deleting_a_script(
    client: TestClient, ana_headers: dict[str, str], ana_script_id: int
) -> None:

    delete_response = client.delete(f"/scripts/{ana_script_id}", headers=ana_headers)
    assert delete_response.status_code == 204

    get_response = client.get(f"/scripts/{ana_script_id}", headers=ana_headers)
    assert get_response.status_code == 404


def test_replacing_a_script(
    client: TestClient,
    ana_headers: dict[str, str],
    ana_creator_id: int,
    ana_script_id: int,
) -> None:

    put_response = client.put(
        f"/scripts/{ana_script_id}",
        json={"title": "Rutina de brazos", "creator_id": ana_creator_id},
        headers=ana_headers,
    )

    assert put_response.status_code == 200
    assert put_response.json()["title"] == "Rutina de brazos"


@pytest.mark.parametrize("field", ["title", "status", "creator_id"])
def test_patch_rejects_null_in_required_fields(
    client: TestClient, ana_headers: dict[str, str], ana_script_id: int, field: str
) -> None:
    patch_response = client.patch(
        f"/scripts/{ana_script_id}", json={field: None}, headers=ana_headers
    )

    assert patch_response.status_code == 422
