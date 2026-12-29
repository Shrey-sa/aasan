"""What signing in needs from the outside world. Each has a replaceable implementation."""

from typing import Protocol
from uuid import UUID

from aasan.identity.domain import Session, SignInAttempt, TokenSet


class IdentityProvider(Protocol):
    """The system that checks passwords. We never see them."""

    def authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str:
        """Return the sign-in page to send a browser to."""
        ...

    async def exchange_code(self, *, code: str, code_verifier: str, nonce: str) -> TokenSet:
        """Swap the one-time code for verified tokens."""
        ...


class SignInAttemptStore(Protocol):
    async def save(self, state: str, attempt: SignInAttempt) -> None: ...

    async def take(self, state: str) -> SignInAttempt | None:
        """Return the attempt and forget it, so that it works only once."""
        ...


class SessionStore(Protocol):
    async def create(self, session: Session) -> str:
        """Save a session and return the secret value for the browser's cookie."""
        ...


class UserRepository(Protocol):
    async def save_from_sign_in(self, *, subject: str, email: str, display_name: str) -> UUID:
        """Add the user, or refresh their details, and return our own ID for them."""
        ...
