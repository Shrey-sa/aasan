"""Builds the app. The only place where real implementations are connected."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.identity.oidc import KeycloakIdentityProvider
from aasan.identity.repository import PostgresUserRepository
from aasan.identity.routes import create_auth_router
from aasan.identity.service import SignInService
from aasan.identity.sessions import RedisSessionStore, RedisSignInAttemptStore
from aasan.shared.clock import SystemClock
from aasan.shared.config import Settings, load_settings
from aasan.shared.db import Database
from aasan.shared.errors import AppError
from aasan.shared.logs import configure_logging
from aasan.shared.web import install_web

API_PREFIX = "/api/v1"


def create_app(
    settings: Settings, *, keycloak_transport: httpx2.AsyncBaseTransport | None = None
) -> FastAPI:
    """Connect everything. Tests pass a transport that stands in for Keycloak."""
    clock = SystemClock()
    database = Database(str(settings.database_url))
    redis = Redis.from_url(str(settings.redis_url), socket_timeout=2, socket_connect_timeout=2)
    keycloak_client = httpx2.AsyncClient(transport=keycloak_transport, timeout=5)
    keycloak = KeycloakIdentityProvider(
        client=keycloak_client,
        clock=clock,
        issuer=settings.oidc_issuer,
        internal_url=settings.oidc_internal_url,
        client_id=settings.oidc_client_id,
        client_secret=settings.oidc_client_secret.get_secret_value(),
        redirect_uri=f"{settings.public_url}{API_PREFIX}/auth/callback",
    )

    def sign_in_service(db: AsyncSession) -> SignInService:
        return SignInService(
            provider=keycloak,
            attempts=RedisSignInAttemptStore(redis),
            sessions=RedisSessionStore(redis),
            users=PostgresUserRepository(db),
            clock=clock,
        )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await keycloak_client.aclose()
        await redis.aclose()
        await database.dispose()

    app = FastAPI(title="Aasan API", version="0.1.0", lifespan=lifespan)
    app.state.database = database
    install_web(app)
    app.include_router(create_auth_router(sign_in_service), prefix=API_PREFIX)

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
    return create_app(load_settings(Settings))
