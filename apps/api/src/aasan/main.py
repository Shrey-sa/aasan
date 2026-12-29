"""Builds the app. The only place where real implementations are connected."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.catalogue.listing import EventListingService
from aasan.catalogue.listing_routes import create_listing_router
from aasan.catalogue.repository import (
    PostgresEventRepository,
    PostgresPublishedEvents,
    PostgresVenueRepository,
)
from aasan.catalogue.routes import create_catalogue_router
from aasan.catalogue.service import CatalogueService
from aasan.identity.dependencies import Access
from aasan.identity.keycloak_admin import KeycloakRoleGranter
from aasan.identity.keycloak_http import KeycloakHttp
from aasan.identity.oidc import KeycloakIdentityProvider
from aasan.identity.organiser_routes import create_organiser_router
from aasan.identity.organisers import OrganiserService
from aasan.identity.repository import PostgresOrganiserRepository, PostgresUserRepository
from aasan.identity.routes import create_identity_router
from aasan.identity.service import SessionService, SignInService
from aasan.identity.sessions import RedisSessionStore, RedisSignInAttemptStore
from aasan.shared.audit_repository import PostgresAuditLog
from aasan.shared.clock import Clock, SystemClock
from aasan.shared.config import Settings, load_settings
from aasan.shared.db import Database
from aasan.shared.errors import AppError
from aasan.shared.logs import configure_logging
from aasan.shared.web import errors, install_web

API_PREFIX = "/api/v1"


def create_app(
    settings: Settings,
    *,
    keycloak_transport: httpx2.AsyncBaseTransport | None = None,
    clock: Clock | None = None,
) -> FastAPI:
    """Connect everything. Tests pass stand-ins for Keycloak and the clock."""
    clock = clock or SystemClock()
    database = Database(str(settings.database_url))
    redis = Redis.from_url(str(settings.redis_url), socket_timeout=2, socket_connect_timeout=2)
    keycloak_client = httpx2.AsyncClient(transport=keycloak_transport, timeout=5)
    keycloak_http = KeycloakHttp(
        client=keycloak_client,
        internal_url=settings.oidc_internal_url,
        client_id=settings.oidc_client_id,
        client_secret=settings.oidc_client_secret.get_secret_value(),
    )
    keycloak = KeycloakIdentityProvider(
        http=keycloak_http,
        clock=clock,
        issuer=settings.oidc_issuer,
        client_id=settings.oidc_client_id,
        redirect_uri=f"{settings.public_url}{API_PREFIX}/auth/callback",
    )

    session_store = RedisSessionStore(redis)
    sessions = SessionService(provider=keycloak, sessions=session_store, clock=clock)
    access = Access(sessions)

    def sign_in_service(db: AsyncSession) -> SignInService:
        return SignInService(
            provider=keycloak,
            attempts=RedisSignInAttemptStore(redis),
            sessions=session_store,
            users=PostgresUserRepository(db),
            clock=clock,
        )

    def organiser_service(db: AsyncSession) -> OrganiserService:
        return OrganiserService(
            organisers=PostgresOrganiserRepository(db),
            roles=KeycloakRoleGranter(keycloak_http),
            sessions=sessions,
            audit=PostgresAuditLog(db),
        )

    def catalogue_service(db: AsyncSession) -> CatalogueService:
        return CatalogueService(
            organisers=organiser_service(db),
            venues=PostgresVenueRepository(db),
            events=PostgresEventRepository(db),
            clock=clock,
        )

    def listing_service(db: AsyncSession) -> EventListingService:
        return EventListingService(events=PostgresPublishedEvents(db), clock=clock)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await keycloak_client.aclose()
        await redis.aclose()
        await database.dispose()

    app = FastAPI(title="Aasan API", version="0.1.0", lifespan=lifespan)
    app.state.database = database
    app.state.redis = redis
    app.state.access = access
    install_web(app)
    app.include_router(
        create_identity_router(
            sign_in_for=sign_in_service,
            organisers_for=organiser_service,
            sessions=sessions,
            access=access,
        ),
        prefix=API_PREFIX,
    )
    app.include_router(
        create_organiser_router(organisers_for=organiser_service, access=access), prefix=API_PREFIX
    )

    app.include_router(create_listing_router(listing_for=listing_service), prefix=API_PREFIX)
    app.include_router(
        create_catalogue_router(
            catalogue_for=catalogue_service, current_user_id=access.current_user_id
        ),
        prefix=API_PREFIX,
    )

    @app.get("/healthz", tags=["operations"])
    async def healthz() -> dict[str, str]:
        """Say that the process is running. Does not check the database."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["operations"], responses=errors(503))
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
