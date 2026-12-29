"""Runs migrations. Used by "alembic upgrade head" and by the tests."""

import asyncio

from alembic import context
from sqlalchemy import Connection
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

# Importing a module that defines tables adds them to the metadata.
import aasan.catalogue.repository
import aasan.identity.repository
import aasan.shared.audit_repository  # noqa: F401
from aasan.shared.config import DatabaseSettings, load_settings
from aasan.shared.db import metadata


def run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()


async def connect_and_run() -> None:
    url = context.config.attributes.get("database_url") or str(
        load_settings(DatabaseSettings).database_url
    )
    engine = create_async_engine(make_url(url).set(drivername="postgresql+asyncpg"))
    async with engine.begin() as connection:
        await connection.run_sync(run)
    await engine.dispose()


asyncio.run(connect_and_run())
