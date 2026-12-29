"""Builds the app. The only place where real implementations are connected."""

from fastapi import FastAPI

from aasan.shared.config import Settings, load_settings


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="Aasan API", version="0.1.0")
    app.state.settings = settings

    @app.get("/healthz", tags=["operations"])
    async def healthz() -> dict[str, str]:
        """Say that the process is running. Does not check the database."""
        return {"status": "ok"}

    return app


def app_from_environment() -> FastAPI:
    """Entry point for the server, which cannot pass settings itself."""
    return create_app(load_settings())
