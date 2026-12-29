"""Web addresses for signing in and out. HTTP only: decisions are made in the services."""

from collections.abc import Callable
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.identity.dependencies import SESSION_COOKIE, Access, OpenSession
from aasan.identity.domain import (
    SESSION_LIFETIME,
    Organiser,
    OrganiserStatus,
    Role,
    Session,
    new_secret,
)
from aasan.identity.organisers import OrganiserService
from aasan.identity.service import SessionService, SignInService
from aasan.shared.db import DbSession
from aasan.shared.web import errors

# Ties a sign-in attempt to the browser that started it.
BROWSER_COOKIE = "aasan_login"
BROWSER_COOKIE_SECONDS = 10 * 60
NO_STORE = {"Cache-Control": "no-store"}

BrowserKey = Annotated[str | None, Cookie(alias=BROWSER_COOKIE)]
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


class MyOrganiser(BaseModel):
    """What applicants may see about their own application."""

    id: UUID
    name: str
    status: OrganiserStatus
    decision_reason: str | None

    @classmethod
    def of(cls, organiser: Organiser) -> Self:
        return cls(
            id=organiser.id,
            name=organiser.name,
            status=organiser.status,
            decision_reason=organiser.decision_reason,
        )


class Me(BaseModel):
    user_id: UUID
    email: str
    display_name: str
    roles: list[Role]
    csrf_token: str
    organiser: MyOrganiser | None


def create_identity_router(
    *,
    sign_in_for: Callable[[AsyncSession], SignInService],
    organisers_for: Callable[[AsyncSession], OrganiserService],
    sessions: SessionService,
    access: Access,
) -> APIRouter:
    router = APIRouter(tags=["sign-in"])

    @router.get(
        "/auth/login", status_code=303, response_class=RedirectResponse, responses=errors(422)
    )
    async def login(
        db: DbSession, return_to: str = "/", browser_key: BrowserKey = None
    ) -> RedirectResponse:
        """Send the browser to the sign-in page."""
        # Reused while it lasts, so that signing in from two tabs works.
        browser_key = browser_key or new_secret()
        address = await sign_in_for(db).start(return_to=return_to, browser_key=browser_key)
        response = RedirectResponse(address, status_code=303, headers=NO_STORE)
        _set_cookie(
            response, BROWSER_COOKIE, browser_key, BROWSER_COOKIE_SECONDS, path="/api/v1/auth"
        )
        return response

    @router.get(
        "/auth/callback",
        status_code=303,
        response_class=RedirectResponse,
        responses=errors(400, 422, 503),
    )
    async def callback(
        db: DbSession,
        state: str | None = None,
        code: str | None = None,
        browser_key: BrowserKey = None,
        previous_token: SessionToken = None,
    ) -> RedirectResponse:
        """Finish signing in when Keycloak sends the browser back."""
        signed_in = await sign_in_for(db).finish(
            state=state, code=code, browser_key=browser_key, previous_token=previous_token
        )
        response = RedirectResponse(signed_in.return_to, status_code=303, headers=NO_STORE)
        lifetime = int(SESSION_LIFETIME.total_seconds())
        _set_cookie(response, SESSION_COOKIE, signed_in.session_token, lifetime, path="/")
        return response

    @router.post("/auth/logout", status_code=204, responses=errors(401, 403))
    async def logout(opened: Annotated[OpenSession, Depends(access.open_session)]) -> Response:
        """Sign out of this browser."""
        await sessions.sign_out(opened.token, opened.session)
        return _signed_out()

    @router.post("/auth/logout-all", status_code=204, responses=errors(401, 403))
    async def logout_all(opened: Annotated[OpenSession, Depends(access.open_session)]) -> Response:
        """Sign out of every browser, for example after losing a phone."""
        await sessions.sign_out_everywhere(opened.session.user_id)
        return _signed_out()

    @router.get("/me", responses=errors(401, 503))
    async def me(
        db: DbSession,
        response: Response,
        session: Annotated[Session, Depends(access.current_session)],
    ) -> Me:
        """Describe the signed-in person, with the token that their changes must carry."""
        response.headers.update(NO_STORE)
        organiser = await organisers_for(db).for_user(session.user_id)
        return Me(
            user_id=session.user_id,
            email=session.tokens.email,
            display_name=session.tokens.display_name,
            roles=sorted(session.tokens.roles),
            csrf_token=session.csrf_token,
            organiser=None if organiser is None else MyOrganiser.of(organiser),
        )

    return router


def _signed_out() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, secure=True, samesite="lax")
    return response


def _set_cookie(response: Response, name: str, value: str, seconds: int, *, path: str) -> None:
    response.set_cookie(
        name,
        value,
        max_age=seconds,
        path=path,
        httponly=True,  # Page scripts cannot read it.
        secure=True,  # Sent only over HTTPS. Browsers make an exception for localhost.
        samesite="lax",  # Other sites cannot send it with their forms.
    )
