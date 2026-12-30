from typing import Any
from uuid import uuid4

import httpx2
import pytest
from fastapi import FastAPI

from aasan.shared.db import Database
from tests.catalogue_steps import EVENTS, LONDON, MUMBAI, add_event, add_venue, approved, bad_fields
from tests.conftest import FakeClock
from tests.fake_keycloak import FakeKeycloak
from tests.signing_in import Person, outcome

LISTING = "/api/v1/events"


@pytest.fixture
async def ravi(app: FastAPI, keycloak: FakeKeycloak, database: Database) -> Person:
    return await approved(app, keycloak, database, "Ravi")


async def publish(person: Person, venue_id: str | None = None, **changes: Any) -> dict[str, Any]:
    event = await add_event(person, venue_id, **changes)
    response = await person.post(f"{EVENTS}/{event['id']}/publish")
    assert response.status_code == 200, response.text
    return event


async def titles(client: httpx2.AsyncClient, **query: Any) -> list[str]:
    response = await client.get(LISTING, params=query)
    assert response.status_code == 200, response.text
    return [event["title"] for event in response.json()["items"]]


async def test_only_published_future_events_are_listed(
    client: httpx2.AsyncClient, ravi: Person, clock: FakeClock
) -> None:
    venue = await add_venue(ravi)
    await add_event(ravi, venue, title="Still a draft")
    cancelled = await publish(ravi, venue, title="Cancelled")
    await ravi.post(f"{EVENTS}/{cancelled['id']}/cancel")
    await publish(ravi, venue, title="Soon", starts_at_local="2027-02-14T19:30")
    await publish(ravi, venue, title="Later", starts_at_local="2027-02-15T19:30")
    assert await titles(client) == ["Soon", "Later"]

    clock.advance(days=41, hours=5)  # From 4 January 09:00 to 14 February 14:00 UTC.
    assert await titles(client) == ["Later"]  # "Soon" starts at this very moment.


async def test_listing_shows_what_a_customer_needs_and_nothing_else(
    client: httpx2.AsyncClient, ravi: Person
) -> None:
    event = await publish(ravi)

    page = (await client.get(LISTING)).json()

    assert page == {
        "items": [
            {
                "id": event["id"],
                "title": "Monsoon Jazz",
                "category": "music",
                "venue": MUMBAI,
                "starts_at": "2027-02-14T14:00:00Z",
                "starts_at_local": "2027-02-14T19:30:00",
                "sales_open_at": "2027-01-15T04:30:00Z",
            }
        ],
        "page": 1,
        "page_size": 12,
        "total": 1,
    }


async def test_events_are_sorted_by_the_moment_they_start(
    client: httpx2.AsyncClient, ravi: Person
) -> None:
    """By the real moment: 7 pm in London comes after 8 pm in Mumbai."""
    london, mumbai = await add_venue(ravi, LONDON), await add_venue(ravi)
    await publish(ravi, london, title="London", starts_at_local="2027-02-14T19:00")
    await publish(ravi, mumbai, title="Mumbai", starts_at_local="2027-02-14T20:00")

    assert await titles(client) == ["Mumbai", "London"]


async def test_filters_combine(client: httpx2.AsyncClient, ravi: Person) -> None:
    mumbai, london = await add_venue(ravi), await add_venue(ravi, LONDON)
    await publish(ravi, mumbai, title="Mumbai music")
    await publish(ravi, mumbai, title="Mumbai comedy", category="comedy")
    await publish(ravi, london, title="London music")

    assert set(await titles(client, city="Mumbai")) == {"Mumbai music", "Mumbai comedy"}
    assert set(await titles(client, category="music")) == {"Mumbai music", "London music"}
    assert await titles(client, city="Mumbai", category="music") == ["Mumbai music"]
    assert await titles(client, city="  mumBAI ", category="music") == ["Mumbai music"]
    assert await titles(client, city="Mumb") == []
    assert await titles(client, city="M%") == []

    only = (await client.get(LISTING, params={"city": "London"})).json()
    assert only["total"] == 1


async def test_same_start_time_never_repeats_or_skips(
    client: httpx2.AsyncClient, ravi: Person
) -> None:
    venue = await add_venue(ravi)
    expected = {(await publish(ravi, venue))["id"] for _ in range(11)}

    seen: list[str] = []
    for page in range(1, 5):
        response = await client.get(LISTING, params={"page": page, "page_size": 3})
        seen += [event["id"] for event in response.json()["items"]]

    assert seen == sorted(expected)


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ({"page": 0}, "page"),
        ({"page": 10_001}, "page"),
        ({"page_size": 0}, "page_size"),
        ({"page_size": 51}, "page_size"),
        ({"category": "opera"}, "category"),
        ({"city": ""}, "city"),
        ({"city": "x" * 81}, "city"),
        ({"city": "Mum\x00bai"}, "city"),
        ({"date": "14-02-2027"}, "date"),
        ({"date": "2027-02-30"}, "date"),
    ],
)
async def test_page_limits_and_filters_are_checked(
    client: httpx2.AsyncClient, query: dict[str, Any], field: str
) -> None:
    assert bad_fields(await client.get(LISTING, params=query)) == {field}


async def test_page_after_last_is_empty(client: httpx2.AsyncClient, ravi: Person) -> None:
    await publish(ravi)

    page = (await client.get(LISTING, params={"page": 2})).json()

    assert page["items"] == []
    assert page["total"] == 1


async def test_detail_adds_the_description(client: httpx2.AsyncClient, ravi: Person) -> None:
    event = await publish(ravi)

    response = await client.get(f"{LISTING}/{event['id']}")

    assert response.status_code == 200
    listed = (await client.get(LISTING)).json()["items"][0]
    assert response.json() == listed | {
        "description": "An evening of jazz.\nDoors open at 6:30 pm."
    }


async def test_only_published_events_have_a_public_page(
    client: httpx2.AsyncClient, ravi: Person
) -> None:
    draft = await add_event(ravi)
    cancelled = await publish(ravi)
    await ravi.post(f"{EVENTS}/{cancelled['id']}/cancel")

    for event_id in (draft["id"], cancelled["id"], str(uuid4())):
        assert outcome(await client.get(f"{LISTING}/{event_id}")) == (404, "not_found")
    # Not even its own organiser sees a draft here.
    assert (await ravi.get(f"{LISTING}/{draft['id']}")).status_code == 404


async def test_past_event_keeps_its_page(
    client: httpx2.AsyncClient, ravi: Person, clock: FakeClock
) -> None:
    """Links in old messages and tickets still work."""
    event = await publish(ravi)
    clock.advance(days=60)

    assert (await client.get(f"{LISTING}/{event['id']}")).status_code == 200


async def test_day_filter_uses_the_calendar_at_the_venue(
    client: httpx2.AsyncClient, ravi: Person
) -> None:
    """Just after midnight in Mumbai it is still the day before in London and in UTC."""
    mumbai, london = await add_venue(ravi), await add_venue(ravi, LONDON)
    await publish(
        ravi, mumbai, title="Mumbai, 00:30 on the 15th", starts_at_local="2027-02-15T00:30"
    )
    await publish(
        ravi, london, title="London, 23:30 on the 14th", starts_at_local="2027-02-14T23:30"
    )

    assert await titles(client, date="2027-02-15") == ["Mumbai, 00:30 on the 15th"]
    assert await titles(client, date="2027-02-14") == ["London, 23:30 on the 14th"]
    assert await titles(client, date="2027-02-14", city="Mumbai") == []


async def test_days_with_events_are_counted(
    client: httpx2.AsyncClient, ravi: Person, clock: FakeClock
) -> None:
    mumbai, london = await add_venue(ravi), await add_venue(ravi, LONDON)
    await add_event(ravi, mumbai)  # A draft is not counted.
    await publish(ravi, mumbai, starts_at_local="2027-02-15T00:30")
    await publish(ravi, mumbai, starts_at_local="2027-02-15T19:30", category="comedy")
    await publish(ravi, london, starts_at_local="2027-02-14T23:30")

    async def days(**query: str) -> list[tuple[str, int]]:
        response = await client.get(f"{LISTING}/days", params=query)
        assert response.status_code == 200, response.text
        return [(day["date"], day["count"]) for day in response.json()]

    assert await days() == [("2027-02-14", 1), ("2027-02-15", 2)]
    assert await days(city="mumbai") == [("2027-02-15", 2)]
    assert await days(city="mumbai", category="comedy") == [("2027-02-15", 1)]

    clock.advance(days=41, hours=20)  # 15 February, 05:00 UTC: two of them have started.
    assert await days() == [("2027-02-15", 1)]


async def test_cities_with_events_are_listed_once(client: httpx2.AsyncClient, ravi: Person) -> None:
    mumbai, london = await add_venue(ravi), await add_venue(ravi, LONDON)
    shouting = await add_venue(ravi, MUMBAI | {"city": "MUMBAI"})
    empty = await add_venue(ravi, MUMBAI | {"city": "Agra"})
    await add_event(ravi, empty)
    for venue in (mumbai, london, shouting):
        await publish(ravi, venue)

    response = await client.get(f"{LISTING}/cities")

    assert response.status_code == 200
    assert [city.lower() for city in response.json()] == ["london", "mumbai"]


async def test_old_time_zone_names_work(client: httpx2.AsyncClient, ravi: Person) -> None:
    """Browsers in India still report this one, and not every database knows it."""
    venue = await add_venue(ravi, MUMBAI | {"timezone": "Asia/Calcutta"})
    await publish(ravi, venue, starts_at_local="2027-02-15T00:30")

    days = await client.get(f"{LISTING}/days")
    assert days.json() == [{"date": "2027-02-15", "count": 1}]


async def test_day_follows_when_an_event_moves(client: httpx2.AsyncClient, ravi: Person) -> None:
    event = await add_event(ravi, starts_at_local="2027-02-14T19:30")
    await ravi.patch(f"{EVENTS}/{event['id']}", {"starts_at_local": "2027-02-20T19:30"})
    await ravi.post(f"{EVENTS}/{event['id']}/publish")

    assert await titles(client, date="2027-02-14") == []
    assert await titles(client, date="2027-02-20") == ["Monsoon Jazz"]
