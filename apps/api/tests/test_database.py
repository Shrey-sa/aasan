import asyncio
from datetime import date
from typing import Any

import httpx2
import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from aasan.main import create_app
from aasan.shared.db import Database, DbSession
from aasan.shared.errors import AppError
from tests.conftest import alembic_config, make_settings


@pytest.fixture
async def notes(database: Database) -> None:
    async with database.session() as session, session.begin():
        await session.execute(
            text("CREATE TABLE notes (body text UNIQUE DEFERRABLE INITIALLY DEFERRED)")
        )


async def count_notes(database: Database) -> int:
    async with database.session() as session:
        return int((await session.execute(text("SELECT count(*) FROM notes"))).scalar_one())


@pytest.fixture(autouse=True)
def routes(request: pytest.FixtureRequest) -> None:
    if "app" not in request.fixturenames:
        return
    app: FastAPI = request.getfixturevalue("app")

    @app.post("/notes/{body}")
    async def add(body: str, db: DbSession) -> dict[str, str]:
        await db.execute(text("INSERT INTO notes VALUES (:body)"), {"body": body})
        if body == "refused":
            raise AppError("refused", 409, "Not allowed.")
        return {"saved": body}


@pytest.mark.usefixtures("notes")
async def test_success_is_saved(client: httpx2.AsyncClient, database: Database) -> None:
    assert (await client.post("/notes/hello")).status_code == 200
    assert await count_notes(database) == 1


@pytest.mark.usefixtures("notes")
async def test_error_undoes_everything(client: httpx2.AsyncClient, database: Database) -> None:
    assert (await client.post("/notes/refused")).status_code == 409
    assert await count_notes(database) == 0


@pytest.mark.usefixtures("notes")
async def test_failed_save_is_never_reported_as_success(
    client: httpx2.AsyncClient, database: Database
) -> None:
    """The duplicate is only found at commit, so the commit must come before the response."""
    await client.post("/notes/same")

    response = await client.post("/notes/same")

    assert response.status_code == 500
    assert await count_notes(database) == 1


def test_day_is_filled_in_for_events_that_exist(empty_database_url: str) -> None:
    """Also for a venue whose time zone the database itself may not know."""
    config = alembic_config(empty_database_url)
    command.upgrade(config, "0004")

    async def run(statement: str) -> list[Any]:
        database = Database(empty_database_url)
        async with database.session() as session, session.begin():
            rows = list(await session.scalars(text(statement)))
        await database.dispose()
        return rows

    asyncio.run(
        run(
            "WITH v AS (INSERT INTO venues (organiser_id, name, city, timezone)"
            " VALUES (gen_random_uuid(), 'Hall', 'Mumbai', 'Asia/Calcutta')"
            " RETURNING id, organiser_id)"
            " INSERT INTO events (organiser_id, venue_id, title, description, category,"
            " starts_at, sales_open_at) SELECT organiser_id, id, 'Late show', '', 'music',"
            " '2027-02-14 19:00+00', '2027-01-01 00:00+00' FROM v RETURNING id"
        )
    )
    command.upgrade(config, "head")

    # 19:00 in UTC is 00:30 on the next day in Mumbai.
    assert asyncio.run(run("SELECT starts_on FROM events")) == [date(2027, 2, 15)]


def test_migrations_up_down_up(empty_database_url: str) -> None:
    config = alembic_config(empty_database_url)

    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")


def test_migrations_match_the_code(database_url: str) -> None:
    command.check(alembic_config(database_url))


async def test_readyz_when_database_is_up(client: httpx2.AsyncClient) -> None:
    response = await client.get("/readyz")

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_readyz_reports_database_down() -> None:
    with TestClient(create_app(make_settings())) as client:
        ready, alive = client.get("/readyz"), client.get("/healthz")

    assert ready.status_code == 503
    assert ready.json()["error"]["code"] == "database_unavailable"
    assert alive.status_code == 200


async def test_database_errors_do_not_reveal_values(database: Database) -> None:
    async with database.session() as session:
        with pytest.raises(Exception, match="no_such_table") as caught:
            await session.execute(
                text("SELECT * FROM no_such_table WHERE secret = :secret"), {"secret": "hunter2"}
            )

    assert "hunter2" not in str(caught.value)
