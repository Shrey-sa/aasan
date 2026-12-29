import asyncio
from typing import Any
from uuid import uuid4

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from aasan.shared.db import Database
from tests.conftest import FakeClock
from tests.fake_keycloak import FakeKeycloak
from tests.signing_in import Person, arrive, outcome

VENUES = "/api/v1/organiser/venues"
EVENTS = "/api/v1/organiser/events"

MUMBAI = {"name": "Blue Frog", "city": "Mumbai", "timezone": "Asia/Kolkata"}
LONDON = {"name": "The Roundhouse", "city": "London", "timezone": "Europe/London"}


async def approved(app: FastAPI, keycloak: FakeKeycloak, database: Database, name: str) -> Person:
    """An organiser. Approval itself is tested elsewhere, so it is written directly."""
    person = await arrive(app, keycloak, name, "organiser")
    await person.post("/api/v1/organisers", {"name": f"{name} Events"})
    async with database.session() as session, session.begin():
        await session.execute(
            text(
                "UPDATE organisers"
                " SET status = 'approved', decided_at = now(), decided_by = m.user_id"
                " FROM organiser_members m JOIN users u ON u.id = m.user_id"
                " WHERE m.organiser_id = organisers.id AND u.keycloak_subject = :subject"
            ),
            {"subject": person.subject},
        )
    return person


@pytest.fixture
async def ravi(app: FastAPI, keycloak: FakeKeycloak, database: Database) -> Person:
    return await approved(app, keycloak, database, "Ravi")


@pytest.fixture
async def meera(app: FastAPI, keycloak: FakeKeycloak, database: Database) -> Person:
    return await approved(app, keycloak, database, "Meera")


async def add_venue(person: Person, venue: dict[str, str] = MUMBAI) -> str:
    response = await person.post(VENUES, venue)
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def draft(venue_id: str, **changes: Any) -> dict[str, Any]:
    return {
        "venue_id": venue_id,
        "title": "Monsoon Jazz",
        "description": "An evening of jazz.\nDoors open at 6:30 pm.",
        "category": "music",
        "starts_at_local": "2027-02-14T19:30",
        "sales_open_at_local": "2027-01-15T10:00",
    } | changes


async def add_event(person: Person, venue_id: str | None = None, **changes: Any) -> dict[str, Any]:
    response = await person.post(EVENTS, draft(venue_id or await add_venue(person), **changes))
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def bad_fields(response: httpx2.Response) -> set[str]:
    assert outcome(response) == (422, "invalid_input")
    return set(response.json()["error"]["fields"])


async def test_unapproved_user_cannot_use_organiser_routes(
    app: FastAPI, keycloak: FakeKeycloak
) -> None:
    """Even with the organiser role: only an approval in our own database counts."""
    person = await arrive(app, keycloak, "Asha", "organiser")
    await person.post("/api/v1/organisers", {"name": "Not approved yet"})

    refused = (403, "organiser_not_approved")
    assert outcome(await person.post(VENUES, MUMBAI)) == refused
    assert outcome(await person.get(VENUES)) == refused
    assert outcome(await person.post(EVENTS, draft(str(uuid4())))) == refused
    assert outcome(await person.get(EVENTS)) == refused
    assert outcome(await person.get(f"{EVENTS}/{uuid4()}")) == refused


async def test_signed_out_visitor_is_sent_to_sign_in(client: httpx2.AsyncClient) -> None:
    assert outcome(await client.get(EVENTS)) == (401, "not_signed_in")
    assert outcome(await client.post(VENUES, json=MUMBAI)) == (401, "not_signed_in")


async def test_venues_belong_to_one_organiser(ravi: Person, meera: Person) -> None:
    await add_venue(ravi, LONDON)
    await add_venue(ravi, MUMBAI)

    names = [venue["name"] for venue in (await ravi.get(VENUES)).json()]
    assert names == ["Blue Frog", "The Roundhouse"]
    assert (await meera.get(VENUES)).json() == []


async def test_unknown_timezone_is_rejected(ravi: Person) -> None:
    response = await ravi.post(VENUES, MUMBAI | {"timezone": "Mumbai"})

    assert bad_fields(response) == {"timezone"}


async def test_new_event_is_a_draft_with_both_times(ravi: Person) -> None:
    event = await add_event(ravi)

    assert event["status"] == "draft"
    assert event["starts_at"] == "2027-02-14T14:00:00Z"
    assert event["starts_at_local"] == "2027-02-14T19:30:00"
    assert event["sales_open_at"] == "2027-01-15T04:30:00Z"
    assert event["description"] == "An evening of jazz.\nDoors open at 6:30 pm."
    assert event["venue"]["timezone"] == "Asia/Kolkata"
    assert (await ravi.get(f"{EVENTS}/{event['id']}")).json() == event


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"title": "ab"}, "title"),
        ({"title": "x" * 121}, "title"),
        ({"title": "Two\nlines"}, "title"),
        ({"description": "x" * 5001}, "description"),
        ({"description": "bell \x07"}, "description"),
        ({"category": "gambling"}, "category"),
        ({"venue_id": str(uuid4())}, "venue_id"),
        ({"starts_at_local": "2027-02-14T19:30+05:30"}, "starts_at_local"),
        ({"starts_at_local": "soon"}, "starts_at_local"),
        ({"starts_at_local": "9999-12-31T23:59", "venue": "UTC-10"}, "starts_at_local"),
        ({"sales_open_at_local": "2027-02-14T19:30"}, "sales_open_at_local"),
        ({"sales_open_at_local": "2027-02-15T10:00"}, "sales_open_at_local"),
    ],
)
async def test_event_details_are_checked(ravi: Person, changes: dict[str, str], field: str) -> None:
    venue = MUMBAI
    if changes.pop("venue", None):
        venue = MUMBAI | {"timezone": "Pacific/Honolulu"}
    venue_id = await add_venue(ravi, venue)

    response = await ravi.post(EVENTS, draft(venue_id) | changes)

    assert bad_fields(response) == {field}


async def test_impossible_local_time_names_its_field(ravi: Person) -> None:
    venue_id = await add_venue(ravi, LONDON)

    start = await ravi.post(EVENTS, draft(venue_id, starts_at_local="2027-03-28T01:30"))
    sales = await ravi.post(
        EVENTS,
        draft(
            venue_id,
            sales_open_at_local="2027-03-28T01:30",
            starts_at_local="2027-04-28T19:00",
        ),
    )

    assert bad_fields(start) == {"starts_at_local"}
    assert bad_fields(sales) == {"sales_open_at_local"}


async def test_other_organisers_event_is_not_found(ravi: Person, meera: Person) -> None:
    path = f"{EVENTS}/{(await add_event(ravi))['id']}"

    missing = (404, "not_found")
    assert outcome(await meera.get(path)) == missing
    assert outcome(await meera.patch(path, {"title": "Stolen"})) == missing
    assert outcome(await meera.post(f"{path}/publish")) == missing
    assert outcome(await meera.post(f"{path}/cancel")) == missing
    assert outcome(await meera.get(f"{EVENTS}/{uuid4()}")) == missing  # The same answer.
    assert (await meera.get(EVENTS)).json()["total"] == 0
    untouched = (await ravi.get(path)).json()
    assert (untouched["title"], untouched["status"]) == ("Monsoon Jazz", "draft")


async def test_other_organisers_venue_cannot_be_used(ravi: Person, meera: Person) -> None:
    ravis_venue = await add_venue(ravi)
    meeras_event = await add_event(meera)

    created = await meera.post(EVENTS, draft(ravis_venue))
    moved = await meera.patch(f"{EVENTS}/{meeras_event['id']}", {"venue_id": ravis_venue})

    assert bad_fields(created) == bad_fields(moved) == {"venue_id"}


async def test_database_also_refuses_another_organisers_venue(
    database: Database, ravi: Person, meera: Person
) -> None:
    """A second lock on the same door, in case the code ever has a mistake."""
    ravis_venue = await add_venue(ravi)
    event = await add_event(meera)

    async with database.session() as session:
        with pytest.raises(IntegrityError, match="fk_events_venue"):
            await session.execute(
                text("UPDATE events SET venue_id = :venue WHERE id = :event"),
                {"venue": ravis_venue, "event": event["id"]},
            )


async def test_draft_can_be_changed(ravi: Person) -> None:
    event = await add_event(ravi)

    response = await ravi.patch(
        f"{EVENTS}/{event['id']}", {"title": "Winter Jazz", "starts_at_local": "2027-02-15T20:00"}
    )

    changed = response.json()
    assert changed["title"] == "Winter Jazz"
    assert changed["starts_at"] == "2027-02-15T14:30:00Z"
    same = ("description", "category", "sales_open_at", "venue", "status", "created_at")
    assert {name: changed[name] for name in same} == {name: event[name] for name in same}


async def test_moving_venue_keeps_the_time_on_the_wall(ravi: Person) -> None:
    """7:30 pm in Mumbai becomes 7:30 pm in London, not 2 pm."""
    event = await add_event(ravi)
    london = await add_venue(ravi, LONDON)

    moved = (await ravi.patch(f"{EVENTS}/{event['id']}", {"venue_id": london})).json()

    assert moved["starts_at_local"] == "2027-02-14T19:30:00"
    assert moved["starts_at"] == "2027-02-14T19:30:00Z"


@pytest.mark.parametrize("changes", [{"title": None}, {"starts_at_local": None}, {"status": "x"}])
async def test_changes_must_make_sense(ravi: Person, changes: dict[str, Any]) -> None:
    event = await add_event(ravi)

    assert bad_fields(await ravi.patch(f"{EVENTS}/{event['id']}", changes)) == set(changes)


async def test_change_cannot_put_sales_after_the_start(ravi: Person) -> None:
    event = await add_event(ravi)

    response = await ravi.patch(f"{EVENTS}/{event['id']}", {"starts_at_local": "2027-01-01T19:30"})

    assert bad_fields(response) == {"sales_open_at_local"}


async def test_cannot_publish_past_event(ravi: Person, clock: FakeClock) -> None:
    event = await add_event(
        ravi, starts_at_local="2027-01-04T15:00", sales_open_at_local="2027-01-01T10:00"
    )
    clock.advance(minutes=30)  # 09:30 UTC is 15:00 in Mumbai: it starts now.

    refused = await ravi.post(f"{EVENTS}/{event['id']}/publish")

    assert outcome(refused) == (409, "event_in_past")


async def test_publish_twice_is_rejected(ravi: Person) -> None:
    event = await add_event(ravi)

    responses = await asyncio.gather(
        *[ravi.post(f"{EVENTS}/{event['id']}/publish") for _ in range(3)]
    )

    assert sorted(response.status_code for response in responses) == [200, 409, 409]
    refused = [outcome(response) for response in responses if response.status_code == 409]
    assert refused == [(409, "already_published")] * 2


async def test_published_event_limits_changes(ravi: Person) -> None:
    event = await add_event(ravi)
    path = f"{EVENTS}/{event['id']}"
    await ravi.post(f"{path}/publish")

    for locked in (
        {"starts_at_local": "2027-02-20T19:30"},
        {"sales_open_at_local": "2027-01-20T10:00"},
        {"category": "comedy"},
        {"venue_id": await add_venue(ravi, LONDON)},
        {"title": "New title", "category": "comedy"},
    ):
        assert outcome(await ravi.patch(path, locked)) == (409, "event_locked")

    allowed = await ravi.patch(
        path,
        # A form sends every field, so repeating a locked value unchanged is fine.
        {"title": "Monsoon Jazz Night", "description": "New", "category": "music"},
    )
    assert allowed.status_code == 200
    assert (allowed.json()["title"], allowed.json()["status"]) == (
        "Monsoon Jazz Night",
        "published",
    )


async def test_cancelling_cannot_be_undone(ravi: Person) -> None:
    event = await add_event(ravi)
    path = f"{EVENTS}/{event['id']}"
    await ravi.post(f"{path}/publish")

    assert (await ravi.post(f"{path}/cancel")).json()["status"] == "cancelled"

    cancelled = (409, "event_cancelled")
    assert outcome(await ravi.post(f"{path}/cancel")) == cancelled
    assert outcome(await ravi.post(f"{path}/publish")) == cancelled
    assert outcome(await ravi.patch(path, {"title": "Back again"})) == cancelled


@pytest.mark.parametrize(
    ("request_line", "refusal"),
    [("edit", "event_locked"), ("publish", "already_published")],
)
async def test_change_waits_for_another_that_is_unfinished(
    ravi: Person, database: Database, request_line: str, refusal: str
) -> None:
    """A change must be judged by the event as it will be, not as it was a moment ago."""
    event = await add_event(ravi)
    path = f"{EVENTS}/{event['id']}"

    async with database.session() as other, other.begin():
        # Someone else is publishing the event, and has not finished yet.
        await other.execute(
            text("UPDATE events SET status = 'published' WHERE id = :id"), {"id": event["id"]}
        )
        if request_line == "edit":
            waiting = asyncio.create_task(ravi.patch(path, {"category": "comedy"}))
        else:
            waiting = asyncio.create_task(ravi.post(f"{path}/publish"))
        await asyncio.sleep(0.3)
        assert not waiting.done()

    assert outcome(await waiting) == (409, refusal)
    assert (await ravi.get(path)).json()["category"] == "music"


async def test_own_events_are_listed_newest_first(ravi: Person) -> None:
    venue_id = await add_venue(ravi)
    for number in range(3):
        await add_event(ravi, venue_id, title=f"Show {number}")

    first = (await ravi.get(EVENTS, page_size=2)).json()
    second = (await ravi.get(EVENTS, page_size=2, page=2)).json()

    assert [event["title"] for event in first["items"]] == ["Show 2", "Show 1"]
    assert [event["title"] for event in second["items"]] == ["Show 0"]
    assert first["total"] == 3
