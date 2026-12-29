import traceback

import pytest
from pydantic import ValidationError

from aasan.shared.config import ConfigurationError, DatabaseSettings, Settings, load_settings
from tests.conftest import make_settings

VALID = {
    "AASAN_DATABASE_URL": "postgresql://user:pw@localhost/aasan",
    "AASAN_REDIS_URL": "redis://localhost/0",
    "AASAN_PUBLIC_URL": "http://localhost:8000",
    "AASAN_OIDC_ISSUER": "http://localhost:8080/realms/aasan",
    "AASAN_OIDC_INTERNAL_URL": "http://keycloak:8080/realms/aasan",
    "AASAN_OIDC_CLIENT_ID": "aasan-api",
    "AASAN_OIDC_CLIENT_SECRET": "hunter2",
}


@pytest.fixture(autouse=True)
def valid_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AASAN_ENVIRONMENT", raising=False)
    for name, value in VALID.items():
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize("name", VALID)
def test_every_setting_is_required(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.delenv(name)

    with pytest.raises(ConfigurationError, match=name):
        load_settings(Settings)


def test_settings_error_never_shows_the_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AASAN_DATABASE_URL", "mysql://user:hunter2@localhost/aasan")

    with pytest.raises(ConfigurationError, match="AASAN_DATABASE_URL") as caught:
        load_settings(Settings)

    # The whole traceback, because that is what ends up in the logs.
    assert "hunter2" not in "".join(traceback.format_exception(caught.value))


def test_printing_settings_hides_secrets() -> None:
    settings = make_settings(
        database_url="postgresql://user:hunter2@localhost/db",
        redis_url="redis://:hunter2@localhost/0",
        oidc_client_secret="hunter2",
    )

    assert "hunter2" not in repr(settings)


def test_settings_read_the_environment() -> None:
    assert load_settings(Settings).database_url.path == "/aasan"


def test_migrations_need_only_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in VALID:
        if name != "AASAN_DATABASE_URL":
            monkeypatch.delenv(name)

    assert load_settings(DatabaseSettings).database_url.path == "/aasan"


@pytest.mark.parametrize("name", ["public_url", "oidc_issuer"])
def test_production_requires_https(name: str) -> None:
    with pytest.raises(ValidationError, match=f"{name} must use https"):
        make_settings(environment="production", **{name: "http://aasan.example"})
