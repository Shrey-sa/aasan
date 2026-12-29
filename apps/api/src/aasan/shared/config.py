"""Settings, read once from environment variables when the app starts."""

from enum import StrEnum
from typing import Annotated

from pydantic import (
    AfterValidator,
    Field,
    HttpUrl,
    PostgresDsn,
    RedisDsn,
    SecretStr,
    TypeAdapter,
    ValidationError,
    ValidationInfo,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_PREFIX = "AASAN_"


class ConfigurationError(Exception):
    """The app cannot start because a setting is missing or invalid."""


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    PRODUCTION = "production"


def _web_address(value: str) -> str:
    TypeAdapter(HttpUrl).validate_python(value)
    return value.rstrip("/")


WebAddress = Annotated[str, AfterValidator(_web_address)]


class DatabaseSettings(BaseSettings):
    """All that a migration needs."""

    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, frozen=True)

    # Addresses that contain passwords are hidden from logs and error output.
    database_url: PostgresDsn = Field(repr=False)


class Settings(DatabaseSettings):
    environment: Environment = Environment.LOCAL
    redis_url: RedisDsn = Field(repr=False)
    # Where people reach Aasan in their browser.
    public_url: WebAddress
    # Where browsers reach Keycloak. Tokens name this address as their issuer.
    oidc_issuer: WebAddress
    # Where the API reaches the same Keycloak, inside the container network.
    oidc_internal_url: WebAddress
    oidc_client_id: str
    oidc_client_secret: SecretStr

    @field_validator("public_url", "oidc_issuer")
    @classmethod
    def _https_in_production(cls, value: str, info: ValidationInfo) -> str:
        production = info.data.get("environment") is Environment.PRODUCTION
        if production and not value.startswith("https://"):
            raise ValueError(f"{info.field_name} must use https in production")
        return value


def load_settings[T: BaseSettings](kind: type[T]) -> T:
    """Read settings, naming every bad variable without revealing its value."""
    try:
        return kind()
    except ValidationError as error:
        problems = [
            f"{ENV_PREFIX}{str(problem['loc'][0]).upper()}: {problem['msg']}"
            for problem in error.errors(include_input=False, include_url=False)
        ]
    raise ConfigurationError("Check these settings:\n" + "\n".join(problems))
