from datetime import UTC, datetime, timedelta

import httpx2
import pytest

from aasan import seed
from aasan.shared.db import Database
from tests.conftest import FakeClock


async def listed(client: httpx2.AsyncClient) -> int:
    return int((await client.get("/api/v1/events")).json()["total"])


async def test_seed_fills_the_public_list(
    client: httpx2.AsyncClient, database: Database, clock: FakeClock
) -> None:
    assert await seed.add_sample_events(database, clock) == 40

    first = (await client.get("/api/v1/events", params={"page_size": 50})).json()
    assert first["total"] == 40
    assert {event["category"] for event in first["items"]} == {
        "music",
        "comedy",
        "theatre",
        "sports",
        "workshop",
    }
    assert len({event["title"] for event in first["items"]}) == 40
    starts = [datetime.fromisoformat(event["starts_at"]) for event in first["items"]]
    assert min(starts) > clock.now()
    assert max(starts) < clock.now() + timedelta(days=60)


async def test_seed_twice_adds_nothing(
    client: httpx2.AsyncClient, database: Database, clock: FakeClock
) -> None:
    await seed.add_sample_events(database, clock)
    assert await seed.add_sample_events(database, clock) == 0
    assert await listed(client) == 40


@pytest.mark.parametrize("environment", ["production", "test", "", None])
async def test_seed_refuses_production(
    client: httpx2.AsyncClient,
    database_url: str,
    monkeypatch: pytest.MonkeyPatch,
    environment: str | None,
) -> None:
    """Also when nobody said where it runs: forgetting a setting must not add fake events."""
    monkeypatch.setenv("AASAN_DATABASE_URL", database_url)
    if environment is None:
        monkeypatch.delenv("AASAN_ENVIRONMENT", raising=False)
    else:
        monkeypatch.setenv("AASAN_ENVIRONMENT", environment)

    with pytest.raises(SystemExit) as stopped:
        await seed.main()

    assert stopped.value.code == "Sample data is only for the local setup. Nothing was added."
    assert await listed(client) == 0


async def test_seed_works_on_any_day_of_the_year(database: Database) -> None:
    """Dates are counted from today, so clocks changing or months ending must not break it."""

    class ChosenDay:
        def now(self) -> datetime:
            return datetime(2028, 2, 28, 23, 59, tzinfo=UTC)

    assert await seed.add_sample_events(database, ChosenDay()) == 40
