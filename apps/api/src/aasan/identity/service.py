"""Use cases for signing in. No framework imports."""

from dataclasses import dataclass, field
from hmac import compare_digest

from aasan.identity.domain import (
    Session,
    SignInAttempt,
    code_challenge,
    fingerprint,
    login_failed,
    new_secret,
    safe_return_path,
)
from aasan.identity.ports import (
    IdentityProvider,
    SessionStore,
    SignInAttemptStore,
    UserRepository,
)
from aasan.shared.clock import Clock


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
        self, *, state: str | None, code: str | None, browser_key: str | None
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
        return SignedIn(session_token=token, return_to=attempt.return_to)
