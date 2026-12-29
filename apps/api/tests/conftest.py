"""Shared test tools: a throwaway database, an app and an HTTP client."""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from hypothesis import settings as hypothesis_settings
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from aasan.main import create_app
from aasan.shared.config import Settings
from aasan.shared.db import Database
from tests.fake_keycloak import FakeKeycloak

API_ROOT = Path(__file__).parents[1]
# Loading a time zone for the first time can be slow, which is not a failure.
hypothesis_settings.register_profile("aasan", deadline=None)
hypothesis_settings.load_profile("aasan")

SERVER_URL_VARIABLE = "AASAN_TEST_DATABASE_SERVER_URL"
REDIS_URL_VARIABLE = "AASAN_TEST_REDIS_URL"


def make_settings(**changes: str) -> Settings:
    """Valid settings for a test. The addresses only work if a fixture replaces them."""
    return Settings.model_validate(
        {
            "database_url": "postgresql://user:pw@127.0.0.1:1/aasan",
            "redis_url": "redis://127.0.0.1:1/0",
            "public_url": "https://aasan.test",
            "oidc_issuer": "https://login.test/realms/aasan",
            "oidc_internal_url": "http://keycloak:8080/realms/aasan",
            "oidc_client_id": "aasan-api",
            "oidc_client_secret": "test-client-secret",
        }
        | changes
    )


def alembic_config(database_url: str) -> Config:
    config = Config(API_ROOT / "alembic.ini")
    config.attributes["database_url"] = database_url
    return config


async def _run_on_server(server_url: str, statement: str) -> None:
    engine = create_async_engine(
        make_url(server_url).set(drivername="postgresql+asyncpg"), isolation_level="AUTOCOMMIT"
    )
    try:
        async with engine.connect() as connection:
            await connection.execute(text(statement))
    finally:
        await engine.dispose()


@pytest.fixture
def empty_database_url() -> Iterator[str]:
    """A new, empty database that is deleted afterwards. Never the one used by "make up"."""
    server_url = os.environ.get(SERVER_URL_VARIABLE)
    if server_url is None:
        pytest.fail(f'{SERVER_URL_VARIABLE} is not set. Run the tests with "make test".')
    name = f"aasan_test_{uuid4().hex}"
    asyncio.run(_run_on_server(server_url, f'CREATE DATABASE "{name}"'))
    yield make_url(server_url).set(database=name).render_as_string(hide_password=False)
    asyncio.run(_run_on_server(server_url, f'DROP DATABASE "{name}" WITH (FORCE)'))


@pytest.fixture
def database_url(empty_database_url: str) -> str:
    """A database with every migration applied."""
    command.upgrade(alembic_config(empty_database_url), "head")
    return empty_database_url


@pytest.fixture
async def database(database_url: str) -> AsyncIterator[Database]:
    database = Database(database_url)
    yield database
    await database.dispose()


@pytest.fixture
async def redis() -> AsyncIterator[Redis]:
    """An empty Redis. Uses its own numbered database, never the one used by "make up"."""
    url = os.environ.get(REDIS_URL_VARIABLE)
    if url is None:
        pytest.fail(f'{REDIS_URL_VARIABLE} is not set. Run the tests with "make test".')
    redis = Redis.from_url(url)
    await redis.flushdb()
    yield redis
    await redis.aclose()


class FakeClock:
    """A clock that moves only when a test moves it."""

    def __init__(self) -> None:
        self._now = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self._now

    def advance(self, **amount: float) -> None:
        self._now += timedelta(**amount)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def keycloak(clock: FakeClock) -> FakeKeycloak:
    return FakeKeycloak(make_settings(), clock)


@pytest.fixture
async def app(
    database_url: str, redis: Redis, keycloak: FakeKeycloak, clock: FakeClock
) -> AsyncIterator[FastAPI]:
    settings = make_settings(database_url=database_url, redis_url=os.environ[REDIS_URL_VARIABLE])
    app = create_app(settings, keycloak_transport=keycloak.transport, clock=clock)
    async with app.router.lifespan_context(app):
        yield app


def new_browser(app: FastAPI) -> httpx2.AsyncClient:
    """A separate browser, with its own cookies."""
    return httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app), base_url="https://aasan.test"
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    async with new_browser(app) as client:
        yield client
