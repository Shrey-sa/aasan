"""A stand-in for Keycloak that signs real tokens, and can be told to misbehave."""

import asyncio
import base64
import hashlib
import hmac
import json
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx2
from joserfc import jwt
from joserfc.jwk import RSAKey

from aasan.shared.clock import Clock
from aasan.shared.config import Settings


class FakeKeycloak:
    def __init__(self, settings: Settings, clock: Clock) -> None:
        self.transport = httpx2.MockTransport(self._answer)
        self.key = RSAKey.generate_key(2048, {"kid": "key-1"})
        self.published_keys = [self.key]
        self.claim_changes: dict[str, Any] = {}
        self.algorithm = "RS256"
        self.failure: int | Exception | None = None
        self.token_requests: list[dict[str, str]] = []
        self.key_requests = 0
        self.renewal_seconds = 0.0
        self.refuse_renewals: str | None = None  # An OAuth error code, such as "invalid_grant".
        self.ended_sessions: list[str] = []
        self._settings = settings
        self._clock = clock
        self._refresh_tokens: dict[str, dict[str, Any]] = {}
        self._codes: dict[str, dict[str, Any]] = {}

    def sign_in(
        self,
        address: str,
        *,
        subject: str = "subject-1",
        email: str = "asha@example.com",
        name: str = "Asha Rao",
        roles: tuple[str, ...] = ("customer",),
    ) -> str:
        """Act as the sign-in page: accept the user and return a code."""
        asked = {key: values[0] for key, values in parse_qs(urlsplit(address).query).items()}
        code = uuid4().hex
        self._codes[code] = {
            "challenge": asked["code_challenge"],
            "redirect_uri": asked["redirect_uri"],
            "claims": {
                "iss": self._settings.oidc_issuer,
                "aud": self._settings.oidc_client_id,
                "sub": subject,
                "email": email,
                "name": name,
                "roles": [*roles, "offline_access"],
                "nonce": asked["nonce"],
            },
        }
        return code

    async def _answer(self, request: httpx2.Request) -> httpx2.Response:
        if isinstance(self.failure, Exception):
            raise self.failure
        if self.failure is not None:
            return httpx2.Response(self.failure, text="<html>broken</html>")
        base = self._settings.oidc_internal_url + "/protocol/openid-connect"
        if str(request.url) == f"{base}/certs":
            self.key_requests += 1
            return httpx2.Response(
                200, json={"keys": [key.as_dict(private=False) for key in self.published_keys]}
            )
        form = {key: values[0] for key, values in parse_qs(request.content.decode()).items()}
        if not self._knows_client(request):
            return httpx2.Response(401, json={"error": "invalid_client"})
        if str(request.url) == f"{base}/logout":
            self.ended_sessions.append(form["refresh_token"])
            self._refresh_tokens.pop(form["refresh_token"], None)
            return httpx2.Response(204)
        assert str(request.url) == f"{base}/token"
        self.token_requests.append(form)
        if form["grant_type"] == "refresh_token":
            return await self._renew(form)
        return self._exchange(form)

    def _knows_client(self, request: httpx2.Request) -> bool:
        credentials = f"{self._settings.oidc_client_id}:test-client-secret"
        expected = "Basic " + base64.b64encode(credentials.encode()).decode()
        return request.headers.get("Authorization") == expected

    @property
    def renewals(self) -> int:
        return sum(form["grant_type"] == "refresh_token" for form in self.token_requests)

    async def _renew(self, form: dict[str, str]) -> httpx2.Response:
        """Like the real one, accept each refresh token only once."""
        claims = self._refresh_tokens.pop(form["refresh_token"], None)
        await asyncio.sleep(self.renewal_seconds)
        if self.refuse_renewals is not None:
            return httpx2.Response(400, json={"error": self.refuse_renewals})
        if claims is None:
            return httpx2.Response(400, json={"error": "invalid_grant"})
        return self._issue({name: value for name, value in claims.items() if name != "nonce"})

    def _exchange(self, form: dict[str, str]) -> httpx2.Response:
        issued = self._codes.pop(form["code"], None)
        challenge = _encode(hashlib.sha256(form["code_verifier"].encode()).digest())
        if (
            issued is None
            or issued["challenge"] != challenge
            or issued["redirect_uri"] != form["redirect_uri"]
        ):
            return httpx2.Response(400, json={"error": "invalid_grant"})
        return self._issue(issued["claims"])

    def _issue(self, claims: dict[str, Any]) -> httpx2.Response:
        refresh_token = f"refresh-{uuid4().hex}"
        self._refresh_tokens[refresh_token] = claims
        return httpx2.Response(
            200,
            json={
                "access_token": "opaque",
                "expires_in": 300,
                "refresh_token": refresh_token,
                "id_token": self._sign(claims),
            },
        )

    def _sign(self, claims: dict[str, Any]) -> str:
        now = int(self._clock.now().timestamp())
        claims = {"iat": now, "exp": now + 300} | claims | self.claim_changes
        claims = {name: value for name, value in claims.items() if value is not None}
        genuine = jwt.encode({"alg": "RS256", "kid": self.key.kid}, claims, self.key)
        if self.algorithm == "RS256":
            return genuine
        head = _encode(json.dumps({"alg": self.algorithm, "kid": self.key.kid}).encode())
        unsigned = f"{head}.{genuine.split('.')[1]}"
        if self.algorithm == "none":
            return f"{unsigned}."
        # A classic attack: sign with the public key, as if it were a shared secret.
        public_key = self.key.as_pem(private=False)
        return f"{unsigned}.{_encode(hmac.digest(public_key, unsigned.encode(), 'sha256'))}"


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()
