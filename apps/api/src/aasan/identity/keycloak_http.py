"""Sends requests to Keycloak and sorts its refusals from its faults."""

from typing import Any

import httpx2
import structlog

from aasan.identity.domain import SignInEnded, login_unavailable

log = structlog.get_logger()


class KeycloakHttp:
    def __init__(
        self, *, client: httpx2.AsyncClient, internal_url: str, client_id: str, client_secret: str
    ) -> None:
        self._client = client
        self._openid = f"{internal_url}/protocol/openid-connect"
        self._credentials = (client_id, client_secret)
        self.admin_url = internal_url.replace("/realms/", "/admin/realms/")

    async def openid_get(self, path: str) -> Any:
        return (await self.send("GET", self._openid + path)).json()

    async def openid_post(self, path: str, form: dict[str, str]) -> httpx2.Response:
        """Ask as our own app, which proves itself with its secret."""
        return await self.send("POST", self._openid + path, auth=self._credentials, data=form)

    async def send(self, method: str, url: str, **options: Any) -> httpx2.Response:
        try:
            response = await self._client.request(method, url, **options)
        except httpx2.HTTPError as error:
            log.warning("keycloak_unreachable", reason=type(error).__name__)
            raise login_unavailable() from None
        if response.is_success:
            return response
        reason = _oauth_error(response)
        log.warning("keycloak_refused", status=response.status_code, reason=reason)
        if reason == "invalid_grant":
            raise SignInEnded
        # Anything else is a fault or a wrong setting of ours. It says nothing about the person.
        raise login_unavailable()


def _oauth_error(response: httpx2.Response) -> str | None:
    try:
        return str(response.json()["error"])
    except (KeyError, TypeError, ValueError):
        return None
