from fastapi.testclient import TestClient

from aasan.main import create_app
from tests.conftest import make_settings


def test_healthz_returns_ok() -> None:
    response = TestClient(create_app(make_settings())).get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
