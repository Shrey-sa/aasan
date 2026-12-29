"""Builds the app. The only place where real implementations are connected."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from aasan.shared.config import Settings, load_settings
from aasan.shared.db import Database
from aasan.shared.errors import AppError
from aasan.shared.logs import configure_logging
from aasan.shared.web import install_web


def create_app(settings: Settings) -> FastAPI:
    database = Database(str(settings.database_url))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await database.dispose()

    app = FastAPI(title="Aasan API", version="0.1.0", lifespan=lifespan)
    app.state.database = database
    install_web(app)

    @app.get("/healthz", tags=["operations"])
    async def healthz() -> dict[str, str]:
        """Say that the process is running. Does not check the database."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["operations"])
    async def readyz() -> dict[str, str]:
        """Say whether the app can serve requests, which needs the database."""
        if not await database.is_ready():
            raise AppError("database_unavailable", 503, "The database cannot be reached.")
        return {"status": "ok"}

    return app


def app_from_environment() -> FastAPI:
    """Entry point for the server, which cannot pass settings itself."""
    configure_logging()
    return create_app(load_settings())
