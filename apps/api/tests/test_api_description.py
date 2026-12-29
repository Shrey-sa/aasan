"""Does the API do what its own description says?

Schemathesis reads the description, invents requests for every route and compares the
answers. It runs against a real server, because that is what clients will talk to.
"""

import asyncio
import os
import threading
from collections.abc import Coroutine, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
import schemathesis
import uvicorn
from fastapi import FastAPI
from hypothesis import HealthCheck, settings
from redis.asyncio import Redis
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import (
    content_type_conformance,
    response_schema_conformance,
    status_code_conformance,
)

from aasan.main import create_app
from aasan.shared.db import Database
from scripts.describe_api import contract_file, describe_api
from tests.catalogue_steps import EVENTS, add_event, approved
from tests.conftest import REDIS_URL_VARIABLE, FakeClock, make_settings
from tests.fake_keycloak import FakeKeycloak
from tests.signing_in import arrive

CHECKS = [
    not_a_server_error,
    status_code_conformance,
    content_type_conformance,
    response_schema_conformance,
]

schema = schemathesis.openapi.from_dict(create_app(make_settings()).openapi())


@dataclass
class LiveServer:
    url: str
    visitors: list[dict[str, str]]  # The headers that each kind of visitor sends.
    organiser_id: str
    draft_id: str
    published_id: str

    def real_ids(self, path: str) -> dict[str, str]:
        if "{organiser_id}" in path:
            return {"organiser_id": self.organiser_id}
        if "{event_id}" in path:
            is_public = "/organiser/" not in path
            return {"event_id": self.published_id if is_public else self.draft_id}
        return {}


class ServerThread:
    """The app on a real port. Its database connections belong to its own event loop."""

    def __init__(self, app: FastAPI) -> None:
        config = uvicorn.Config(app, host="127.0.0.1", port=0, log_config=None, access_log=False)
        self._server = uvicorn.Server(config)
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def _serve(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._server.serve())

    def start(self) -> str:
        self._thread.start()
        while not self._server.started:
            assert self._thread.is_alive(), "The server stopped while starting"
            self._thread.join(0.01)
        port = self._server.servers[0].sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}"

    def run[T](self, step: Coroutine[Any, Any, T]) -> T:
        return asyncio.run_coroutine_threadsafe(step, self._loop).result(timeout=30)

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(10)
        self._loop.close()


@pytest.fixture
def live(database_url: str) -> Iterator[LiveServer]:
    clock = FakeClock()
    keycloak = FakeKeycloak(make_settings(), clock)
    redis_url = os.environ[REDIS_URL_VARIABLE]
    app = create_app(
        make_settings(database_url=database_url, redis_url=redis_url),
        keycloak_transport=keycloak.transport,
        clock=clock,
    )

    server = ServerThread(app)
    url = server.start()

    async def prepare() -> LiveServer:
        async with Redis.from_url(redis_url) as redis:
            await redis.flushdb()
        database = Database(database_url)
        ravi = await approved(app, keycloak, database, "Ravi", "admin")
        await database.dispose()
        applicant = await arrive(app, keycloak, "Meera")
        application = await applicant.post("/api/v1/organisers", {"name": "Meera Events"})
        draft, published = await add_event(ravi), await add_event(ravi)
        await ravi.post(f"{EVENTS}/{published['id']}/publish")
        cookies = "; ".join(f"{name}={value}" for name, value in ravi.browser.cookies.items())
        everything_allowed = {"Cookie": cookies, "X-CSRF-Token": (await ravi.me())["csrf_token"]}
        return LiveServer(
            url=url,
            visitors=[{}, everything_allowed],
            organiser_id=application.json()["id"],
            draft_id=draft["id"],
            published_id=published["id"],
        )

    yield server.run(prepare())
    server.stop()


@schema.parametrize()
@settings(
    max_examples=40,
    # The same requests on every run, so that a check never fails by chance.
    derandomize=True,
    # One server for each route is enough. It does not need to be fresh for each request.
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_every_answer_is_described(case: schemathesis.Case[Any], live: LiveServer) -> None:
    invented, real = dict(case.path_parameters), live.real_ids(case.operation.path)
    # Invented IDs never exist, so without real ones no request would get further than 404.
    for ids in [invented, real] if real else [invented]:
        case.path_parameters = ids
        for headers in live.visitors:
            case.call_and_validate(
                base_url=live.url, headers=headers, checks=CHECKS, allow_redirects=False, timeout=10
            )


def test_every_error_is_described_with_our_own_shape() -> None:
    """FastAPI would describe its own shape for invalid input, which we never send."""
    for path, operations in schema.raw_schema["paths"].items():
        for method, operation in operations.items():
            for status, response in operation["responses"].items():
                if int(status) >= 400:
                    shape = response["content"]["application/json"]["schema"]["$ref"]
                    assert shape.endswith("/ErrorResponse"), f"{method} {path} {status}"


def test_saved_description_is_up_to_date() -> None:
    """The TypeScript client is generated from the saved file, so it must match the code."""
    saved = contract_file().read_text(encoding="utf-8")
    assert saved == describe_api(), 'The API has changed. Run "make contracts".'
