"""Gives people roles in Keycloak."""

import structlog

from aasan.identity.domain import Role, SignInEnded, identity_unavailable
from aasan.identity.keycloak_http import KeycloakHttp
from aasan.shared.errors import AppError

# Without this scope Keycloak refuses admin requests, so sign-in tokens cannot make them.
ADMIN_SCOPE = "kc-admin-api"

log = structlog.get_logger()


class KeycloakRoleGranter:
    def __init__(self, http: KeycloakHttp) -> None:
        self._http = http

    async def grant_role(self, subject: str, role: Role) -> None:
        try:
            await self._grant(subject, role)
        except (AppError, SignInEnded, KeyError, ValueError) as error:
            log.warning("role_not_granted", role=role, reason=type(error).__name__)
            raise identity_unavailable() from None

    async def _grant(self, subject: str, role: Role) -> None:
        answer = await self._http.openid_post(
            "/token", {"grant_type": "client_credentials", "scope": ADMIN_SCOPE}
        )
        headers = {"Authorization": f"Bearer {answer.json()['access_token']}"}
        roles = f"{self._http.admin_url}/users/{subject}/role-mappings/realm"

        granted = (await self._http.send("GET", roles, headers=headers)).json()
        if any(entry["name"] == role for entry in granted):
            return
        available = (await self._http.send("GET", f"{roles}/available", headers=headers)).json()
        wanted = [entry for entry in available if entry["name"] == role]
        if not wanted:
            raise ValueError("Keycloak does not have this role")
        await self._http.send("POST", roles, headers=headers, json=wanted)
