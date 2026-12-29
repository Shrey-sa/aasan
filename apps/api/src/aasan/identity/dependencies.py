"""Decides who may use a route. Routes ask for one of these instead of checking themselves."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from aasan.identity.domain import Role, Session, csrf_failed, forbidden
from aasan.identity.service import SessionService

SESSION_COOKIE = "aasan_session"
CSRF_HEADER = "X-CSRF-Token"
# These only read. Every other method changes something, so it needs the CSRF token.
READING_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    roles: frozenset[Role]


@dataclass(frozen=True)
class OpenSession:
    token: str
    session: Session


class Access:
    def __init__(self, sessions: SessionService) -> None:
        self._sessions = sessions

    async def open_session(self, request: Request) -> OpenSession:
        """The session as saved. Enough for signing out, which must work without Keycloak."""
        token = request.cookies.get(SESSION_COOKIE, "")
        session = await self._sessions.find(token)
        if request.method not in READING_METHODS:
            _check_csrf(request, session)
        return OpenSession(token=token, session=session)

    async def current_session(self, request: Request) -> Session:
        """The session, after asking Keycloak again if the last answer is too old."""
        opened = await self.open_session(request)
        return await self._sessions.renew_if_due(opened.token, opened.session)

    async def current_user(self, request: Request) -> CurrentUser:
        session = await self.current_session(request)
        return CurrentUser(user_id=session.user_id, roles=session.tokens.roles)

    async def current_user_id(self, request: Request) -> UUID:
        """For other modules, which need to know who is asking but nothing more."""
        return (await self.current_user(request)).user_id

    def require_role(self, role: Role) -> Callable[..., Awaitable[CurrentUser]]:
        async def check(
            user: Annotated[CurrentUser, Depends(self.current_user)],
        ) -> CurrentUser:
            if role not in user.roles:
                raise forbidden()
            return user

        return check


def _check_csrf(request: Request, session: Session) -> None:
    """Prove that our own page sent this request.

    Another site can make a browser send our cookie, but it cannot read this token.
    """
    offered = request.headers.get(CSRF_HEADER, "")
    if not compare_digest(offered.encode(), session.csrf_token.encode()):
        raise csrf_failed()
