"""The database connection, and one transaction for each request."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated, cast

import structlog
from fastapi import Depends
from sqlalchemy import MetaData, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.requests import Request

# Every table belongs to this. Fixed naming lets migrations refer to constraints.
metadata = MetaData(
    naming_convention={
        "ix": "ix_%(column_0_label)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)

READY_TIMEOUT_SECONDS = 2

log = structlog.get_logger()


class Database:
    def __init__(self, url: str) -> None:
        self._engine = create_async_engine(
            make_url(url).set(drivername="postgresql+asyncpg"),
            pool_pre_ping=True,  # Replace connections that broke while idle.
            hide_parameters=True,  # Keep user data out of error messages.
            connect_args={"timeout": 5, "command_timeout": 10},
        )
        self.session = async_sessionmaker(self._engine, expire_on_commit=False)

    async def is_ready(self) -> bool:
        try:
            async with asyncio.timeout(READY_TIMEOUT_SECONDS), self._engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except Exception as error:
            # Whatever the reason, the answer to "can you serve requests?" is no.
            log.warning("database_unavailable", reason=type(error).__name__)
            return False
        return True

    async def dispose(self) -> None:
        await self._engine.dispose()


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """Give a request its own transaction: saved on success, undone on any error."""
    database = cast("Database", request.app.state.database)
    async with database.session() as session, session.begin():
        yield session


# Routes ask for this type instead of calling get_db themselves. The scope matters:
# without it, FastAPI sends the response first and saves afterwards, so a save that
# fails would already have been reported to the user as a success.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
