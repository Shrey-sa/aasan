import asyncio
from typing import Annotated, Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi import Depends, FastAPI
from redis.asyncio import Redis

from aasan.identity.dependencies import Access, CurrentUser
from aasan.identity.domain import Role
from tests.conftest import FakeClock, new_browser
from tests.fake_keycloak import FakeKeycloak

ME = "/api/v1/me"
LOGOUT = "/api/v1/auth/logout"
LOGOUT_ALL = "/api/v1/auth/logout-all"


@pytest.fixture(autouse=True)
def routes(app: FastAPI) -> list[str]:
    """Routes like those that later tasks add. Returns a list of the changes made."""
    access: Access = app.state.access
    changes: list[str] = []

    @app.api_route("/change", methods=["POST", "PUT", "PATCH", "DELETE"])
    async def change(user: Annotated[CurrentUser, Depends(access.current_user)]) -> None:
        changes.append(str(user.user_id))

    @app.get("/admin")
    async def admin(user: Annotated[CurrentUser, Depends(access.require_role(Role.ADMIN))]) -> None:
        changes.append(str(user.user_id))

    return changes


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
    return response.status_code, response.json()["error"]["code"]


async def test_me_describes_the_signed_in_person(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    csrf_token = await sign_in(client, keycloak, roles=("customer", "admin"))

    response = await client.get(ME)

    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert len(body.pop("user_id")) == 36
    assert body == {
        "email": "asha@example.com",
        "display_name": "Asha Rao",
        "roles": ["admin", "customer"],
        "csrf_token": csrf_token,
    }


@pytest.mark.parametrize("cookie", [None, "made-up", ""])
async def test_no_session_is_rejected(client: httpx2.AsyncClient, cookie: str | None) -> None:
    if cookie is not None:
        client.cookies.set("aasan_session", cookie, domain="aasan.test")

    assert outcome(await client.get(ME)) == (401, "not_signed_in")
    assert outcome(await client.post(LOGOUT)) == (401, "not_signed_in")


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("headers", [{}, {"X-CSRF-Token": "wrong"}, {b"X-CSRF-Token": b"\xe9"}])
async def test_missing_or_wrong_csrf_is_rejected(
    client: httpx2.AsyncClient,
    keycloak: FakeKeycloak,
    routes: list[str],
    method: str,
    headers: dict[str, str],
) -> None:
    await sign_in(client, keycloak)

    response = await client.request(method, "/change", headers=headers)

    assert outcome(response) == (403, "csrf_failed")
    assert routes == []


async def test_correct_csrf_is_accepted(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, routes: list[str]
) -> None:
    csrf_token = await sign_in(client, keycloak)

    assert (await client.post("/change", headers={"X-CSRF-Token": csrf_token})).status_code == 200
    assert len(routes) == 1


async def test_csrf_token_from_another_session_is_rejected(
    app: FastAPI, client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    await sign_in(client, keycloak)
    async with new_browser(app) as attacker:
        attackers_token = await sign_in(attacker, keycloak, subject="attacker")

    response = await client.post("/change", headers={"X-CSRF-Token": attackers_token})

    assert outcome(response) == (403, "csrf_failed")


async def test_idle_session_ends_after_30_minutes(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, redis: Redis
) -> None:
    await sign_in(client, keycloak)
    [key] = [key async for key in redis.scan_iter("session:*")]

    await redis.expire(key, 60)  # As if 29 minutes have passed.
    assert (await client.get(ME)).status_code == 200
    assert 1790 <= await redis.ttl(key) <= 1800  # Using it starts the 30 minutes again.

    await redis.pexpire(key, 1)  # As if the full 30 minutes have passed.
    await asyncio.sleep(0.01)
    assert outcome(await client.get(ME)) == (401, "not_signed_in")


async def test_active_session_ends_after_8_hours(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock, redis: Redis
) -> None:
    await sign_in(client, keycloak)
    for _ in range(47):  # Used every 10 minutes, for 7 hours and 50 minutes.
        clock.advance(minutes=10)
        assert (await client.get(ME)).status_code == 200

    clock.advance(minutes=10)

    assert outcome(await client.get(ME)) == (401, "not_signed_in")
    assert [key async for key in redis.scan_iter("session:*")] == []


async def test_renewal_brings_new_details(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock
) -> None:
    await sign_in(client, keycloak, roles=("customer", "admin"))
    await client.get(ME)
    assert keycloak.renewals == 0  # Not needed for the first 5 minutes.

    clock.advance(minutes=6)
    keycloak.claim_changes = {"name": "Asha Iyer", "roles": ["customer"]}

    me = (await client.get(ME)).json()
    assert (me["display_name"], me["roles"]) == ("Asha Iyer", ["customer"])
    assert keycloak.renewals == 1
    clock.advance(minutes=6)  # The new refresh token was saved, so it can renew again.
    assert (await client.get(ME)).status_code == 200


async def test_two_tabs_refresh_once(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock
) -> None:
    await sign_in(client, keycloak)
    clock.advance(minutes=6)
    keycloak.renewal_seconds = 0.1

    responses = await asyncio.gather(*[client.get(ME) for _ in range(5)])

    assert [response.status_code for response in responses] == [200] * 5
    assert keycloak.renewals == 1


async def test_refused_refresh_ends_session(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock, redis: Redis
) -> None:
    """Keycloak refuses when, for example, an admin has disabled the account."""
    await sign_in(client, keycloak)
    clock.advance(minutes=6)
    keycloak.refuse_renewals = "invalid_grant"

    assert outcome(await client.get(ME)) == (401, "not_signed_in")
    assert [key async for key in redis.scan_iter("session:*")] == []


@pytest.mark.parametrize("failure", [500, httpx2.ConnectError("refused"), "unauthorized_client"])
async def test_keycloak_outage_keeps_session(
    client: httpx2.AsyncClient,
    keycloak: FakeKeycloak,
    clock: FakeClock,
    failure: int | Exception | str,
) -> None:
    """Our own trouble, or a wrong setting, must not sign everybody out."""
    await sign_in(client, keycloak)
    clock.advance(minutes=6)
    if isinstance(failure, str):
        keycloak.refuse_renewals = failure
    else:
        keycloak.failure = failure

    assert outcome(await client.get(ME)) == (503, "login_unavailable")

    if not isinstance(failure, str):  # The fake uses up the token before it refuses.
        keycloak.failure = None
        assert (await client.get(ME)).status_code == 200


async def test_renewal_never_adds_a_role(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock
) -> None:
    """New rights need a new sign-in, because that is where the one-time code is asked for."""
    await sign_in(client, keycloak)
    clock.advance(minutes=6)
    keycloak.claim_changes = {"roles": ["customer", "admin"]}

    assert outcome(await client.get(ME)) == (401, "not_signed_in")
    assert len(keycloak.ended_sessions) == 1


async def test_renewal_for_another_person_ends_session(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock
) -> None:
    await sign_in(client, keycloak)
    clock.advance(minutes=6)
    keycloak.claim_changes = {"sub": "somebody-else"}

    assert outcome(await client.get(ME)) == (401, "not_signed_in")


async def test_logout_ends_this_session_everywhere_it_lives(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, redis: Redis
) -> None:
    csrf_token = await sign_in(client, keycloak)
    old_cookie = client.cookies["aasan_session"]

    response = await client.post(LOGOUT, headers={"X-CSRF-Token": csrf_token})

    assert response.status_code == 204
    assert "aasan_session" not in client.cookies
    assert len(keycloak.ended_sessions) == 1
    assert [key async for key in redis.scan_iter("*session*")] == []
    client.cookies.set("aasan_session", old_cookie, domain="aasan.test")
    assert outcome(await client.get(ME)) == (401, "not_signed_in")


async def test_logout_needs_csrf_token(client: httpx2.AsyncClient, keycloak: FakeKeycloak) -> None:
    await sign_in(client, keycloak)

    assert outcome(await client.post(LOGOUT)) == (403, "csrf_failed")
    assert (await client.get(ME)).status_code == 200


async def test_logout_works_when_keycloak_is_down(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock
) -> None:
    csrf_token = await sign_in(client, keycloak)
    clock.advance(minutes=6)
    keycloak.failure = 500

    response = await client.post(LOGOUT, headers={"X-CSRF-Token": csrf_token})

    assert response.status_code == 204
    assert "aasan_session" not in client.cookies


async def test_logout_all_ends_every_session(
    app: FastAPI, client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    csrf_token = await sign_in(client, keycloak)
    async with new_browser(app) as phone, new_browser(app) as stranger:
        await sign_in(phone, keycloak)
        await sign_in(stranger, keycloak, subject="stranger")

        response = await client.post(LOGOUT_ALL, headers={"X-CSRF-Token": csrf_token})

        assert response.status_code == 204
        assert outcome(await client.get(ME)) == (401, "not_signed_in")
        assert outcome(await phone.get(ME)) == (401, "not_signed_in")
        assert (await stranger.get(ME)).status_code == 200
    assert len(keycloak.ended_sessions) == 2


async def test_logout_during_renewal_stays_signed_out(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, clock: FakeClock, redis: Redis
) -> None:
    csrf_token = await sign_in(client, keycloak)
    clock.advance(minutes=6)
    keycloak.renewal_seconds = 0.2
    renewing = asyncio.create_task(client.get(ME))
    await asyncio.sleep(0.1)

    await client.post(LOGOUT, headers={"X-CSRF-Token": csrf_token})

    assert outcome(await renewing) == (401, "not_signed_in")
    assert [key async for key in redis.scan_iter("session:*")] == []


async def test_signing_in_again_replaces_the_old_session(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, redis: Redis
) -> None:
    await sign_in(client, keycloak)
    await sign_in(client, keycloak)

    assert len([key async for key in redis.scan_iter("session:*")]) == 1


async def test_unreadable_session_means_signed_out(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, redis: Redis
) -> None:
    """A new release may change what a session holds. Old ones must not cause errors."""
    await sign_in(client, keycloak)
    [key] = [key async for key in redis.scan_iter("session:*")]
    await redis.set(key, b'{"from": "an older release"}')

    assert outcome(await client.get(ME)) == (401, "not_signed_in")


async def test_customer_cannot_open_admin_routes(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, routes: list[str]
) -> None:
    assert outcome(await client.get("/admin")) == (401, "not_signed_in")
    await sign_in(client, keycloak)
    assert outcome(await client.get("/admin")) == (403, "forbidden")
    assert routes == []


async def test_admin_can_open_admin_routes(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    await sign_in(client, keycloak, roles=("customer", "admin"))

    assert (await client.get("/admin")).status_code == 200


async def test_redis_outage_does_not_look_like_signed_out(
    app: FastAPI, client: httpx2.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.cookies.set("aasan_session", "anything", domain="aasan.test")
    await app.state.redis.aclose()
    monkeypatch.setitem(app.state.redis.connection_pool.connection_kwargs, "port", 1)

    assert outcome(await client.get(ME)) == (503, "login_unavailable")
