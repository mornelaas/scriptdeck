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


def test_deleting_a_creator_hides_it(
    client: TestClient, ana_headers: dict[str, str], ana_creator_id: int
) -> None:
    delete_response = client.delete(f"/creators/{ana_creator_id}", headers=ana_headers)
    assert delete_response.status_code == 204

    list_response = client.get("/creators", headers=ana_headers)
    assert list_response.json() == []


def test_another_user_cannot_delete_a_creator(
    client: TestClient, beto_headers: dict[str, str], ana_creator_id: int
) -> None:

    delete_response = client.delete(f"/creators/{ana_creator_id}", headers=beto_headers)
    assert delete_response.status_code == 404


def test_a_deleted_creator_is_hidden_from_admins(
    client: TestClient,
    ana_headers: dict[str, str],
    admin_headers: dict[str, str],
    ana_creator_id: int,
) -> None:
    delete_response = client.delete(f"/creators/{ana_creator_id}", headers=ana_headers)
    assert delete_response.status_code == 204

    get_response = client.get(
        f"/creators/{ana_creator_id}/scripts", headers=admin_headers
    )
    assert get_response.status_code == 404


def test_patch_rejects_null_name(
    client: TestClient,
    ana_headers: dict[str, str],
    ana_creator_id: int,
) -> None:
    patch_response = client.patch(
        f"/creators/{ana_creator_id}",
        headers=ana_headers,
        json={"name": None},
    )
    assert patch_response.status_code == 422


def test_owner_can_rename_a_creator(
    client: TestClient,
    ana_headers: dict[str, str],
    ana_creator_id: int,
) -> None:
    patch_response = client.patch(
        f"/creators/{ana_creator_id}",
        headers=ana_headers,
        json={"name": "Ana Strength"},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["name"] == "Ana Strength"


def test_another_user_cannot_patch_a_creator(
    client: TestClient,
    beto_headers: dict[str, str],
    ana_creator_id: int,
) -> None:
    patch_response = client.patch(
        f"/creators/{ana_creator_id}",
        headers=beto_headers,
        json={"name": "Ana Strength"},
    )
    assert patch_response.status_code == 404


def test_patch_can_clear_the_niche(
    client: TestClient,
    ana_headers: dict[str, str],
    ana_creator_id: int,
) -> None:
    patch_response = client.patch(
        f"/creators/{ana_creator_id}",
        headers=ana_headers,
        json={"niche": None},
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["niche"] is None
