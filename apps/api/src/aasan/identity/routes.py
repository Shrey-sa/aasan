"""Web addresses for signing in. HTTP only: decisions are made in the service."""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Cookie
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.identity.domain import new_secret
from aasan.identity.service import SignInService
from aasan.shared.db import DbSession

SESSION_COOKIE = "aasan_session"
SESSION_COOKIE_SECONDS = 8 * 60 * 60
# Ties a sign-in attempt to the browser that started it.
BROWSER_COOKIE = "aasan_login"
BROWSER_COOKIE_SECONDS = 10 * 60

BrowserKey = Annotated[str | None, Cookie(alias=BROWSER_COOKIE)]


def create_auth_router(service_for: Callable[[AsyncSession], SignInService]) -> APIRouter:
    router = APIRouter(prefix="/auth", tags=["sign-in"])

    @router.get("/login", status_code=303)
    async def login(
        db: DbSession, return_to: str = "/", browser_key: BrowserKey = None
    ) -> RedirectResponse:
        """Send the browser to the sign-in page."""
        # Reused while it lasts, so that signing in from two tabs works.
        browser_key = browser_key or new_secret()
        address = await service_for(db).start(return_to=return_to, browser_key=browser_key)
        response = _redirect(address)
        _set_cookie(
            response, BROWSER_COOKIE, browser_key, BROWSER_COOKIE_SECONDS, path="/api/v1/auth"
        )
        return response

    @router.get("/callback", status_code=303)
    async def callback(
        db: DbSession,
        state: str | None = None,
        code: str | None = None,
        browser_key: BrowserKey = None,
    ) -> RedirectResponse:
        """Finish signing in when Keycloak sends the browser back."""
        signed_in = await service_for(db).finish(state=state, code=code, browser_key=browser_key)
        response = _redirect(signed_in.return_to)
        _set_cookie(
            response, SESSION_COOKIE, signed_in.session_token, SESSION_COOKIE_SECONDS, path="/"
        )
        return response

    return router


def _redirect(address: str) -> RedirectResponse:
    return RedirectResponse(address, status_code=303, headers={"Cache-Control": "no-store"})


def _set_cookie(
    response: RedirectResponse, name: str, value: str, seconds: int, *, path: str
) -> None:
    response.set_cookie(
        name,
        value,
        max_age=seconds,
        path=path,
        httponly=True,  # Page scripts cannot read it.
        secure=True,  # Sent only over HTTPS. Browsers make an exception for localhost.
        samesite="lax",  # Other sites cannot send it with their forms.
    )
