import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    "path, method",
    [
        ("/scripts/{script_id}", "get"),
        ("/scripts/{script_id}", "put"),
        ("/scripts/{script_id}", "patch"),
        ("/scripts/{script_id}", "delete"),
        ("/creators/{creator_id}/scripts", "get"),
        ("/creators/{creator_id}", "patch"),
        ("/creators/{creator_id}", "delete"),
    ],
)
def test_routes_that_can_return_404_document_it(
    client: TestClient, path: str, method: str
) -> None:
    schema = client.get("/openapi.json").json()

    responses = schema["paths"][path][method]["responses"]

    assert "404" in responses
