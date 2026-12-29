"""Steps for organisers, venues and events, shared by several test files."""

from typing import Any

import httpx2
from fastapi import FastAPI
from sqlalchemy import text

from aasan.shared.db import Database
from tests.fake_keycloak import FakeKeycloak
from tests.signing_in import Person, arrive, outcome

VENUES = "/api/v1/organiser/venues"
EVENTS = "/api/v1/organiser/events"

MUMBAI = {"name": "Blue Frog", "city": "Mumbai", "timezone": "Asia/Kolkata"}
LONDON = {"name": "The Roundhouse", "city": "London", "timezone": "Europe/London"}


async def approved(
    app: FastAPI, keycloak: FakeKeycloak, database: Database, name: str, *roles: str
) -> Person:
    """An organiser. Approval itself is tested elsewhere, so it is written directly."""
    person = await arrive(app, keycloak, name, "organiser", *roles)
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
