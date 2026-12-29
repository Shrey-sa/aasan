"""Shared test tools: a throwaway database, an app and an HTTP client."""

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import httpx2
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from aasan.main import create_app
from aasan.shared.config import Settings
from aasan.shared.db import Database

API_ROOT = Path(__file__).parents[1]
SERVER_URL_VARIABLE = "AASAN_TEST_DATABASE_SERVER_URL"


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
async def app(database_url: str) -> AsyncIterator[FastAPI]:
    app = create_app(Settings.model_validate({"database_url": database_url}))
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
