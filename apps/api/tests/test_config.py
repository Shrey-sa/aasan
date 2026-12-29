import traceback

import pytest

from aasan.shared.config import ConfigurationError, Settings, load_settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AASAN_DATABASE_URL", raising=False)


def test_settings_require_database_url() -> None:
    with pytest.raises(ConfigurationError, match="AASAN_DATABASE_URL"):
        load_settings()


def test_settings_error_never_shows_the_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AASAN_DATABASE_URL", "mysql://user:hunter2@localhost/aasan")

    with pytest.raises(ConfigurationError, match="AASAN_DATABASE_URL") as caught:
        load_settings()

    # The whole traceback, because that is what ends up in the logs.
    assert "hunter2" not in "".join(traceback.format_exception(caught.value))


def test_printing_settings_hides_the_password() -> None:
    settings = Settings.model_validate({"database_url": "postgresql://user:hunter2@localhost/db"})

    assert "hunter2" not in repr(settings)


def test_settings_read_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AASAN_DATABASE_URL", "postgresql://user:pw@localhost/aasan")

    assert load_settings().database_url.path == "/aasan"
