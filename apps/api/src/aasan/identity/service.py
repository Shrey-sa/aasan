"""Use cases for signing in. No framework imports."""

from contextlib import suppress
from dataclasses import dataclass, field, replace
from hmac import compare_digest
from uuid import UUID

from aasan.identity.domain import (
    SESSION_LIFETIME,
    Session,
    SignInAttempt,
    SignInEnded,
    code_challenge,
    fingerprint,
    login_failed,
    new_secret,
    not_signed_in,
    safe_return_path,
)
from aasan.identity.ports import (
    IdentityProvider,
    SessionStore,
    SignInAttemptStore,
    UserRepository,
)
from aasan.shared.clock import Clock
from aasan.shared.errors import AppError


@dataclass(frozen=True)
class SignedIn:
    session_token: str = field(repr=False)
    return_to: str


class SignInService:
    def __init__(
        self,
        *,
        provider: IdentityProvider,
        attempts: SignInAttemptStore,
        sessions: SessionStore,
        users: UserRepository,
        clock: Clock,
    ) -> None:
        self._provider = provider
        self._attempts = attempts
        self._sessions = sessions
        self._users = users
        self._clock = clock

    async def start(self, *, return_to: str, browser_key: str) -> str:
        """Remember this attempt and return the address of the sign-in page."""
        state, nonce, verifier = new_secret(), new_secret(), new_secret()
        await self._attempts.save(
            state,
            SignInAttempt(
                nonce=nonce,
                code_verifier=verifier,
                return_to=safe_return_path(return_to),
                browser_key_hash=fingerprint(browser_key),
            ),
        )
        return self._provider.authorization_url(
            state=state, nonce=nonce, code_challenge=code_challenge(verifier)
        )

    async def finish(
        self,
        *,
        state: str | None,
        code: str | None,
        browser_key: str | None,
        previous_token: str | None = None,
    ) -> SignedIn:
        """Check that this browser started the attempt, then create the session."""
        if not state or not code or not browser_key:
            raise login_failed()
        attempt = await self._attempts.take(state)
        if attempt is None or not compare_digest(
            attempt.browser_key_hash, fingerprint(browser_key)
        ):
            raise login_failed()

        tokens = await self._provider.exchange_code(
            code=code, code_verifier=attempt.code_verifier, nonce=attempt.nonce
        )
        user_id = await self._users.save_from_sign_in(
            subject=tokens.subject, email=tokens.email, display_name=tokens.display_name
        )
        token = await self._sessions.create(
            Session(
                user_id=user_id,
                csrf_token=new_secret(),
                created_at=self._clock.now(),
                tokens=tokens,
            )
        )
        if previous_token:
            await self._sessions.delete(previous_token)
        return SignedIn(session_token=token, return_to=attempt.return_to)


class SessionService:
    """Looks after a session from the first request to signing out."""

    def __init__(self, *, provider: IdentityProvider, sessions: SessionStore, clock: Clock) -> None:
        self._provider = provider
        self._sessions = sessions
        self._clock = clock

    async def find(self, token: str) -> Session:
        session = await self._sessions.get(token) if token else None
        if session is None:
            raise not_signed_in()
        if self._clock.now() - session.created_at >= SESSION_LIFETIME:
            await self.sign_out(token, session)
            raise not_signed_in()
        return session

    async def renew_if_due(self, token: str, session: Session) -> Session:
        """Ask Keycloak every few minutes whether this person may still be signed in."""
        if not self._renewal_is_due(session):
            return session
        async with self._sessions.lock(token):
            # Another tab may have renewed it while we waited. Trying again with the old
            # refresh token would look like theft to Keycloak, and end the session.
            session = await self.find(token)
            if not self._renewal_is_due(session):
                return session
            return await self._renew(token, session)

    async def sign_out(self, token: str, session: Session) -> None:
        await self._sessions.delete(token)
        await self._end_at_provider(session)

    async def sign_out_everywhere(self, user_id: UUID) -> None:
        for session in await self._sessions.delete_all_for_user(user_id):
            await self._end_at_provider(session)

    def _renewal_is_due(self, session: Session) -> bool:
        return self._clock.now() >= session.tokens.access_expires_at

    async def _renew(self, token: str, session: Session) -> Session:
        try:
            tokens = await self._provider.refresh(session.tokens.refresh_token)
        except SignInEnded:
            await self._sessions.delete(token)
            raise not_signed_in() from None

        renewed = replace(session, tokens=tokens)
        same_person = tokens.subject == session.tokens.subject
        # A new role needs a new sign-in, where Keycloak can ask for a one-time code.
        gained_role = not tokens.roles <= session.tokens.roles
        if not same_person or gained_role:
            await self.sign_out(token, renewed)
            raise not_signed_in()
        if not await self._sessions.update(token, renewed):
            # Signed out while we were asking. Do not bring the session back.
            await self._end_at_provider(renewed)
            raise not_signed_in()
        return renewed

    async def _end_at_provider(self, session: Session) -> None:
        # Our own session is already gone, so signing out succeeds even if Keycloak is down.
        with suppress(AppError):
            await self._provider.end_session(session.tokens.refresh_token)
