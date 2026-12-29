import json
import logging
from collections.abc import Iterator
from typing import Any

import httpx2
import pytest
import structlog
from fastapi import FastAPI

from aasan.shared.logs import configure_logging


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    structlog.reset_defaults()


def read_logs(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


async def test_request_id_is_returned_and_logged(
    app: FastAPI, client: httpx2.AsyncClient, capsys: pytest.CaptureFixture[str]
) -> None:
    @app.get("/work")
    async def work() -> None:
        structlog.get_logger().info("working")

    configure_logging()

    response = await client.get("/work", headers={"X-Request-ID": "abc-123"})

    assert response.headers["X-Request-ID"] == "abc-123"
    working, finished = read_logs(capsys)
    assert (working["event"], working["request_id"]) == ("working", "abc-123")
    assert finished["event"] == "request_finished"
    assert finished["request_id"] == "abc-123"
    assert (finished["method"], finished["path"], finished["status"]) == ("GET", "/work", 200)
    assert finished["duration_ms"] >= 0


@pytest.mark.parametrize("unsafe", ["a" * 65, "abc 123", 'x"}{"event":"forged', "", "é"])
async def test_unsafe_request_id_is_replaced(client: httpx2.AsyncClient, unsafe: str) -> None:
    response = await client.get("/healthz", headers=[(b"X-Request-ID", unsafe.encode("latin-1"))])

    returned = response.headers["X-Request-ID"]
    assert returned != unsafe
    assert len(returned) == 32
    assert returned.isalnum()


async def test_each_request_gets_its_own_id(client: httpx2.AsyncClient) -> None:
    first = await client.get("/healthz")
    second = await client.get("/healthz")

    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


async def test_query_text_is_never_logged(
    client: httpx2.AsyncClient, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging()

    await client.get("/nowhere?code=secret-login-code")

    output = capsys.readouterr().out
    assert "/nowhere" in output
    assert "secret-login-code" not in output


async def test_unexpected_error_is_logged_with_its_cause(
    app: FastAPI, client: httpx2.AsyncClient, capsys: pytest.CaptureFixture[str]
) -> None:
    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("the real cause")

    configure_logging()

    response = await client.get("/boom")

    failure = next(line for line in read_logs(capsys) if line["event"] == "unexpected_error")
    assert failure["request_id"] == response.json()["error"]["request_id"]
    assert "the real cause" in failure["exception"]


async def test_health_checks_do_not_fill_the_logs(
    client: httpx2.AsyncClient, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging()

    await client.get("/healthz")

    assert read_logs(capsys) == []
