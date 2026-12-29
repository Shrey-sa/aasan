"""Steps for signing in, shared by several test files."""

from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2

from tests.fake_keycloak import FakeKeycloak

ME = "/api/v1/me"


async def sign_in(browser: httpx2.AsyncClient, keycloak: FakeKeycloak, **person: Any) -> str:
    """Sign in and return the CSRF token."""
    response = await browser.get("/api/v1/auth/login")
    address = response.headers["Location"]
    response = await browser.get(
        "/api/v1/auth/callback",
        params={
            "state": parse_qs(urlsplit(address).query)["state"][0],
            "code": keycloak.sign_in(address, **person),
        },
    )
    assert response.status_code == 303
    return str((await browser.get(ME)).json()["csrf_token"])


def outcome(response: httpx2.Response) -> tuple[int, str]:
    """The status and error code, which are what clients act on."""
    return response.status_code, response.json()["error"]["code"]
