"""Talks to Keycloak using OpenID Connect."""

from contextlib import suppress
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import structlog
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import KeySet

from aasan.identity.domain import (
    Role,
    SignInEnded,
    TokenSet,
    login_failed,
)
from aasan.identity.keycloak_http import KeycloakHttp
from aasan.shared.clock import Clock

# Only this kind of signature is accepted, whatever the token itself claims to use.
ALGORITHMS = ["RS256"]
CLOCK_DIFFERENCE_SECONDS = 30

log = structlog.get_logger()


class KeycloakIdentityProvider:
    def __init__(
        self,
        *,
        http: KeycloakHttp,
        clock: Clock,
        issuer: str,
        client_id: str,
        redirect_uri: str,
    ) -> None:
        self._http = http
        self._clock = clock
        self._issuer = issuer
        self._client_id = client_id
        self._redirect_uri = redirect_uri
        self._keys: KeySet | None = None

    def authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str:
        query = urlencode(
            {
                "response_type": "code",
                "client_id": self._client_id,
                "redirect_uri": self._redirect_uri,
                "scope": "openid profile email",
                "state": state,
                "nonce": nonce,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
                # Always ask for the password, and the one-time code where it applies.
                "prompt": "login",
            }
        )
        return f"{self._issuer}/protocol/openid-connect/auth?{query}"

    async def exchange_code(self, *, code: str, code_verifier: str, nonce: str) -> TokenSet:
        try:
            answer = await self._http.openid_post(
                "/token",
                {
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": self._redirect_uri,
                    "code_verifier": code_verifier,
                },
            )
            return await self._read_tokens(answer.json(), nonce=nonce)
        except SignInEnded:
            raise login_failed() from None

    async def refresh(self, refresh_token: str) -> TokenSet:
        answer = await self._http.openid_post(
            "/token", {"grant_type": "refresh_token", "refresh_token": refresh_token}
        )
        # There is no nonce to compare: this answers us, not a browser.
        return await self._read_tokens(answer.json(), nonce=None)

    async def end_session(self, refresh_token: str) -> None:
        with suppress(SignInEnded):
            await self._http.openid_post("/logout", {"refresh_token": refresh_token})

    async def _read_tokens(self, answer: Any, *, nonce: str | None) -> TokenSet:
        try:
            claims = await self._verify(answer["id_token"], nonce)
            return TokenSet(
                subject=claims["sub"],
                email=claims["email"],
                display_name=claims.get("name") or claims["email"],
                # Keycloak also sends roles of its own, which mean nothing to us.
                roles=frozenset(Role(role) for role in claims.get("roles", []) if role in Role),
                access_expires_at=self._clock.now() + timedelta(seconds=answer["expires_in"]),
                refresh_token=answer["refresh_token"],
            )
        except (JoseError, KeyError, TypeError, ValueError) as error:
            log.warning("sign_in_token_rejected", reason=type(error).__name__)
            raise SignInEnded from None

    async def _verify(self, id_token: str, nonce: str | None) -> dict[str, Any]:
        """Check who signed the token, who it is for, and that it answers this attempt."""
        if self._keys is None:
            await self._load_keys()
        try:
            token = jwt.decode(id_token, self._known_keys, algorithms=ALGORITHMS)
        except (JoseError, ValueError):
            # Keycloak may have started using a new key, so look once more.
            await self._load_keys()
            token = jwt.decode(id_token, self._known_keys, algorithms=ALGORITHMS)
        jwt.JWTClaimsRegistry(
            now=lambda: int(self._clock.now().timestamp()),
            leeway=CLOCK_DIFFERENCE_SECONDS,
            iss={"essential": True, "value": self._issuer},
            aud={"essential": True, "value": self._client_id},
            exp={"essential": True},
        ).validate(token.claims)
        if nonce is not None and token.claims.get("nonce") != nonce:
            raise ValueError("The token answers another sign-in attempt")
        if token.claims.get("azp", self._client_id) != self._client_id:
            raise ValueError("The token was issued to another app")
        return token.claims

    @property
    def _known_keys(self) -> KeySet:
        if self._keys is None:
            raise ValueError("Keycloak's keys have not been loaded")
        return self._keys

    async def _load_keys(self) -> None:
        self._keys = KeySet.import_key_set(await self._http.openid_get("/certs"))
