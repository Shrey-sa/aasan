import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fastapi import FastAPI
from joserfc.jwk import RSAKey
from redis.asyncio import Redis
from sqlalchemy import text

from aasan.main import create_app
from aasan.shared.db import Database
from tests.conftest import make_settings
from tests.fake_keycloak import FakeKeycloak

LOGIN = "/api/v1/auth/login"
CALLBACK = "/api/v1/auth/callback"


async def start(client: httpx2.AsyncClient, return_to: str = "/events") -> tuple[str, str]:
    """Begin signing in. Returns the Keycloak address and the state inside it."""
    response = await client.get(LOGIN, params={"return_to": return_to})
    assert response.status_code == 303
    address = response.headers["Location"]
    return address, parse_qs(urlsplit(address).query)["state"][0]


async def finish(client: httpx2.AsyncClient, state: str, code: str) -> httpx2.Response:
    return await client.get(CALLBACK, params={"state": state, "code": code})


def session_cookies(response: httpx2.Response) -> list[str]:
    cookies = response.headers.get_list("Set-Cookie")
    return [cookie for cookie in cookies if cookie.startswith("aasan_session=")]


async def users(database: Database) -> list[dict[str, str]]:
    async with database.session() as session:
        rows = await session.execute(
            text("SELECT keycloak_subject, email, display_name FROM users ORDER BY created_at")
        )
        return [dict(row) for row in rows.mappings()]


async def test_login_redirect_has_state_nonce_and_pkce(client: httpx2.AsyncClient) -> None:
    address, _ = await start(client)

    parts, asked = urlsplit(address), parse_qs(urlsplit(address).query)
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == (
        "https://login.test/realms/aasan/protocol/openid-connect/auth"
    )
    assert asked["response_type"] == ["code"]
    assert asked["client_id"] == ["aasan-api"]
    assert asked["redirect_uri"] == ["https://aasan.test/api/v1/auth/callback"]
    assert asked["scope"] == ["openid profile email"]
    assert asked["code_challenge_method"] == ["S256"]
    assert len(asked["code_challenge"][0]) == 43
    assert len(asked["state"][0]) >= 43
    assert len(asked["nonce"][0]) >= 43


async def test_every_attempt_uses_new_secrets(client: httpx2.AsyncClient) -> None:
    first, second = [parse_qs(urlsplit((await start(client))[0]).query) for _ in range(2)]

    assert all(first[name] != second[name] for name in ("state", "nonce", "code_challenge"))


async def test_callback_creates_user_and_secure_cookie(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, database: Database
) -> None:
    address, state = await start(client, "/events?city=Pune")

    response = await finish(client, state, keycloak.sign_in(address))

    assert response.status_code == 303
    assert response.headers["Location"] == "/events?city=Pune"
    assert response.headers["Cache-Control"] == "no-store"
    [cookie] = session_cookies(response)
    assert {"HttpOnly", "Secure", "SameSite=lax", "Path=/"} <= set(cookie.split("; "))
    assert await users(database) == [
        {
            "keycloak_subject": "subject-1",
            "email": "asha@example.com",
            "display_name": "Asha Rao",
        }
    ]


async def test_second_login_reuses_user(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, database: Database
) -> None:
    address, state = await start(client)
    first = await finish(client, state, keycloak.sign_in(address))
    address, state = await start(client)
    second = await finish(
        client, state, keycloak.sign_in(address, email="asha@new.example", name="Asha R")
    )

    assert session_cookies(first) != session_cookies(second)
    assert await users(database) == [
        {
            "keycloak_subject": "subject-1",
            "email": "asha@new.example",
            "display_name": "Asha R",
        }
    ]


async def assert_refused(response: httpx2.Response, database: Database) -> None:
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "login_failed"
    assert session_cookies(response) == []
    assert await users(database) == []


async def test_callback_rejects_wrong_state(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, database: Database
) -> None:
    address, _ = await start(client)

    await assert_refused(await finish(client, "wrong", keycloak.sign_in(address)), database)


async def test_callback_rejects_reused_state(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    address, state = await start(client)
    assert (await finish(client, state, keycloak.sign_in(address))).status_code == 303

    again = await finish(client, state, keycloak.sign_in(address))

    assert again.json()["error"]["code"] == "login_failed"


async def test_callback_rejects_another_browser(
    app: FastAPI, client: httpx2.AsyncClient, keycloak: FakeKeycloak, database: Database
) -> None:
    """An attacker must not be able to sign a victim in to the attacker's account."""
    address, state = await start(client)
    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="https://aasan.test") as victim:
        await start(victim)
        response = await finish(victim, state, keycloak.sign_in(address))

    await assert_refused(response, database)


async def test_two_tabs_can_both_sign_in(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    first_address, first_state = await start(client, "/first")
    second_address, second_state = await start(client, "/second")

    first = await finish(client, first_state, keycloak.sign_in(first_address))
    second = await finish(client, second_state, keycloak.sign_in(second_address))

    assert [first.headers["Location"], second.headers["Location"]] == ["/first", "/second"]


async def test_cancelled_sign_in_is_a_clear_error(
    client: httpx2.AsyncClient, database: Database
) -> None:
    _, state = await start(client)

    response = await client.get(CALLBACK, params={"state": state, "error": "access_denied"})

    await assert_refused(response, database)


@pytest.mark.parametrize(
    "unsafe",
    [
        "https://evil.example",
        "//evil.example",
        "/\\evil.example",
        "/\t/evil.example",
        "/\n/evil.example",
        "javascript:alert(1)",
        "events",
        "",
        "/" + "a" * 2048,
    ],
)
async def test_return_to_stays_on_site(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, unsafe: str
) -> None:
    address, state = await start(client, unsafe)

    response = await finish(client, state, keycloak.sign_in(address))

    assert response.headers["Location"] == "/"


async def test_redis_never_holds_raw_cookie_value(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, redis: Redis
) -> None:
    address, state = await start(client)
    waiting = b" ".join([k + b" " + (await redis.get(k) or b"") async for k in redis.scan_iter()])
    assert state.encode() not in waiting
    assert client.cookies["aasan_login"].encode() not in waiting

    await finish(client, state, keycloak.sign_in(address))

    token = client.cookies["aasan_session"]
    [key] = [key async for key in redis.scan_iter()]
    assert key.decode() == "session:" + hashlib.sha256(token.encode()).hexdigest()
    saved = await redis.get(key)
    assert saved is not None
    assert token.encode() not in saved
    assert json.loads(saved)["tokens"]["roles"] == ["customer"]
    assert 0 < await redis.ttl(key) <= 1800


async def test_unfinished_sign_in_expires(client: httpx2.AsyncClient, redis: Redis) -> None:
    await start(client)

    [key] = [key async for key in redis.scan_iter()]
    assert 0 < await redis.ttl(key) <= 600


@pytest.mark.parametrize(
    "changes",
    [
        {"iss": "https://evil.example/realms/aasan"},
        {"aud": "another-app"},
        {"aud": ["aasan-api", "another-app"], "azp": "another-app"},
        {"exp": 1},
        {"exp": None},
        {"nonce": "replayed"},
        {"nonce": None},
        {"sub": None},
        {"email": None},
    ],
    ids=str,
)
async def test_bad_token_contents_are_rejected(
    client: httpx2.AsyncClient,
    keycloak: FakeKeycloak,
    database: Database,
    changes: dict[str, object],
) -> None:
    keycloak.claim_changes = changes
    address, state = await start(client)

    await assert_refused(await finish(client, state, keycloak.sign_in(address)), database)


@pytest.mark.parametrize("algorithm", ["none", "HS256"])
async def test_forged_signatures_are_rejected(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, database: Database, algorithm: str
) -> None:
    keycloak.algorithm = algorithm
    address, state = await start(client)

    await assert_refused(await finish(client, state, keycloak.sign_in(address)), database)


async def test_token_signed_by_an_unknown_key_is_rejected(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, database: Database
) -> None:
    keycloak.key = RSAKey.generate_key(2048, {"kid": "key-1"})  # Same name, different key.
    address, state = await start(client)

    await assert_refused(await finish(client, state, keycloak.sign_in(address)), database)


async def test_keycloak_can_change_its_signing_key(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak
) -> None:
    for _ in range(2):
        address, state = await start(client)
        assert (await finish(client, state, keycloak.sign_in(address))).status_code == 303
    assert keycloak.key_requests == 1  # The key is remembered between sign-ins.

    keycloak.key = RSAKey.generate_key(2048, {"kid": "key-2"})
    keycloak.published_keys.append(keycloak.key)
    address, state = await start(client)

    assert (await finish(client, state, keycloak.sign_in(address))).status_code == 303
    assert keycloak.key_requests == 2


@pytest.mark.parametrize("failure", [500, httpx2.ConnectError("refused"), httpx2.ReadTimeout("")])
async def test_keycloak_outage_is_reported_as_temporary(
    client: httpx2.AsyncClient, keycloak: FakeKeycloak, failure: int | Exception
) -> None:
    address, state = await start(client)
    code = keycloak.sign_in(address)
    keycloak.failure = failure

    response = await finish(client, state, code)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "login_unavailable"


async def test_redis_outage_is_reported_as_temporary() -> None:
    transport = httpx2.ASGITransport(app=create_app(make_settings()))
    async with httpx2.AsyncClient(transport=transport, base_url="https://aasan.test") as client:
        response = await client.get(LOGIN)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "login_unavailable"
