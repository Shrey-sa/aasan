"""Settings, read once from environment variables when the app starts."""

from enum import StrEnum

from pydantic import Field, PostgresDsn, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PREFIX = "AASAN_"


class ConfigurationError(Exception):
    """The app cannot start because a setting is missing or invalid."""


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, frozen=True)

    environment: Environment = Environment.LOCAL
    # Hidden from logs and error output because it contains the password.
    database_url: PostgresDsn = Field(repr=False)


def load_settings() -> Settings:
    """Read settings, naming every bad variable without revealing its value."""
    try:
        return Settings()
    except ValidationError as error:
        problems = [
            f"{ENV_PREFIX}{str(problem['loc'][0]).upper()}: {problem['msg']}"
            for problem in error.errors(include_input=False, include_url=False)
        ]
    raise ConfigurationError("Check these settings:\n" + "\n".join(problems))
