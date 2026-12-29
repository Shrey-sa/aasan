"""Steps for signing in, shared by several test files."""

from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
from fastapi import FastAPI

from tests.conftest import new_browser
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


class Person:
    """Somebody with their own browser, already signed in."""

    def __init__(self, browser: httpx2.AsyncClient, csrf_token: str, subject: str) -> None:
        self.browser = browser
        self.subject = subject
        self._headers = {"X-CSRF-Token": csrf_token}

    async def post(self, path: str, body: Any = None) -> httpx2.Response:
        return await self.browser.post(path, json=body, headers=self._headers)

    async def patch(self, path: str, body: Any) -> httpx2.Response:
        return await self.browser.patch(path, json=body, headers=self._headers)

    async def get(self, path: str, **query: Any) -> httpx2.Response:
        return await self.browser.get(path, params=query)

    async def me(self) -> dict[str, Any]:
        response = await self.browser.get(ME)
        assert response.status_code == 200
        body: dict[str, Any] = response.json()
        return body


async def arrive(app: FastAPI, keycloak: FakeKeycloak, name: str, *roles: str) -> Person:
    browser, subject = new_browser(app), name.lower()
    token = await sign_in(
        browser,
        keycloak,
        subject=subject,
        email=f"{subject}@example.com",
        name=name,
        roles=("customer", *roles),
    )
    return Person(browser, token, subject)
