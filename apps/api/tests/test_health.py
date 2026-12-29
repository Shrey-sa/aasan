from fastapi.testclient import TestClient

from aasan.main import create_app
from aasan.shared.config import Settings


def test_healthz_returns_ok() -> None:
    settings = Settings.model_validate({"database_url": "postgresql://user:pw@localhost/aasan"})

    response = TestClient(create_app(settings)).get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
