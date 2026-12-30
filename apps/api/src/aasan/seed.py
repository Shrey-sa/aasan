"""Fills the local setup with sample events and accounts. Run it with "make seed"."""

import asyncio
import os
import sys
import time as system_time
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from uuid import UUID

import httpx2
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from aasan import sample_accounts
from aasan.catalogue.domain import Category, EventDraft
from aasan.catalogue.repository import PostgresEventRepository, PostgresVenueRepository
from aasan.catalogue.service import CatalogueService
from aasan.shared.clock import Clock, SystemClock
from aasan.shared.config import DatabaseSettings, WebAddress, load_settings
from aasan.shared.db import Database

# Belongs to nobody who can sign in, so sample events cannot be changed by accident.
SAMPLE_ORGANISER = UUID("5a3b1e00-0000-4000-8000-000000000001")
TIMEZONE = "Asia/Kolkata"

VENUES = {
    "hall": ("Kaveri Hall", "Bengaluru"),
    "studio": ("Studio Nine", "Bengaluru"),
    "basement": ("The Basement", "Mumbai"),
    "stage": ("Lantern Stage", "Mumbai"),
    "ground": ("Maidan Ground", "Delhi"),
    "workshop": ("Mitti Studio", "Delhi"),
}

MUSIC, COMEDY, THEATRE, SPORTS, WORKSHOP = Category

# Title, kind, venue, days from today, hour, minute.
EVENTS: list[tuple[str, Category, str, int, int, int]] = [
    ("Three Sitars, One Night", MUSIC, "hall", 3, 19, 30),
    ("Nobody Asked", COMEDY, "basement", 1, 21, 0),
    ("The Last Tram", THEATRE, "stage", 2, 20, 0),
    ("Lakeside 5K", SPORTS, "ground", 4, 6, 0),
    ("Clay for Beginners", WORKSHOP, "workshop", 5, 18, 0),
    ("Letters to a Lost City", THEATRE, "studio", 3, 21, 15),
    ("The Paper Elephant", THEATRE, "stage", 6, 16, 0),
    ("Tabla After Dark", MUSIC, "basement", 7, 22, 0),
    ("My Mother Is on Line Two", COMEDY, "studio", 8, 20, 30),
    ("Sunrise Cricket Sixes", SPORTS, "ground", 9, 6, 30),
    ("Block Printing by Hand", WORKSHOP, "workshop", 9, 11, 0),
    ("Songs My Grandfather Hummed", MUSIC, "hall", 10, 19, 0),
    ("Two Chairs and a Kettle", THEATRE, "studio", 11, 19, 30),
    ("Open Mic, Closed Eyes", COMEDY, "basement", 12, 21, 0),
    ("The Brass Band That Would Not Stop", MUSIC, "ground", 13, 18, 30),
    ("Bread, Slowly", WORKSHOP, "workshop", 14, 9, 30),
    ("Midnight Kabaddi", SPORTS, "ground", 15, 23, 0),
    ("A House With Nine Doors", THEATRE, "stage", 16, 20, 0),
    ("Late for My Own Wedding", COMEDY, "stage", 17, 20, 30),
    ("Flute and Rain", MUSIC, "studio", 18, 19, 0),
    ("Film Photography in One Roll", WORKSHOP, "workshop", 19, 10, 0),
    ("City Night Ride 20", SPORTS, "ground", 20, 21, 30),
    ("Four Violins in a Car Park", MUSIC, "basement", 21, 20, 0),
    ("The Understudy", THEATRE, "hall", 22, 19, 30),
    ("Please Do Not Clap Yet", COMEDY, "hall", 23, 20, 0),
    ("Ink and Bamboo", WORKSHOP, "workshop", 24, 15, 0),
    ("Bass Without Borders", MUSIC, "basement", 25, 22, 30),
    ("Rooftop Badminton Finals", SPORTS, "ground", 26, 17, 0),
    ("The Tailor of Platform Six", THEATRE, "stage", 27, 20, 0),
    ("Uncle Knows Best", COMEDY, "basement", 28, 21, 0),
    ("Repair Your Own Bicycle", WORKSHOP, "workshop", 29, 11, 0),
    ("One Raag, Four Seasons", MUSIC, "hall", 30, 18, 30),
    ("Salt", THEATRE, "studio", 31, 20, 0),
    ("Monsoon League Opening Match", SPORTS, "ground", 32, 16, 30),
    ("Everything Is Fine, I Checked", COMEDY, "studio", 33, 20, 30),
    ("Choir of a Hundred Strangers", MUSIC, "stage", 34, 19, 0),
    ("Indigo Dyeing Day", WORKSHOP, "workshop", 35, 10, 0),
    ("The Lighthouse Has Moved", THEATRE, "hall", 36, 19, 30),
    ("Barefoot Hill Run", SPORTS, "ground", 37, 6, 0),
    (
        "An Unreasonably Long Evening of Songs, Stories and Interruptions by Everybody Who Came",
        COMEDY,
        "stage",
        38,
        19,
        0,
    ),
]

DESCRIPTIONS = {
    MUSIC: "Played without amplification, so the quiet parts stay quiet.\n\n"
    "Late arrivals wait for the first pause.",
    COMEDY: "One hour, one microphone and no interval.\n\nThe front row may be spoken to.",
    THEATRE: "Ninety minutes in one act.\n\nThe doors close when the lights go down.",
    SPORTS: "Open to everybody who can finish the warm-up.\n\nBring water and shoes that fit.",
    WORKSHOP: "For people who have never tried it. All materials are included.\n\n"
    "You take home what you make.",
}


class SeedSettings(DatabaseSettings):
    oidc_internal_url: WebAddress
    # Only this program gets it. The API must never hold the password of Keycloak's admin.
    keycloak_admin_password: SecretStr


@dataclass(frozen=True)
class SampleOrganiser:
    """Stands in for the identity module, which would ask who is signed in."""

    async def approved_organiser_for(self, user_id: UUID) -> UUID | None:
        return user_id


def _catalogue(session: AsyncSession, clock: Clock) -> CatalogueService:
    return CatalogueService(
        organisers=SampleOrganiser(),
        venues=PostgresVenueRepository(session),
        events=PostgresEventRepository(session),
        clock=clock,
    )


async def add_sample_events(database: Database, clock: Clock) -> int:
    """Add the events through the normal service, so that every normal rule applies."""
    async with database.session() as session, session.begin():
        catalogue = _catalogue(session, clock)
        if await catalogue.list_venues(SAMPLE_ORGANISER):
            return 0

        venue_ids = {
            key: (
                await catalogue.add_venue(SAMPLE_ORGANISER, name=name, city=city, timezone=TIMEZONE)
            ).id
            for key, (name, city) in VENUES.items()
        }
        today = clock.now().date()
        for title, category, venue, days, hour, minute in EVENTS:
            starts_at = datetime.combine(today + timedelta(days=days), time(hour, minute))
            draft = EventDraft(
                venue_id=venue_ids[venue],
                title=title,
                description=DESCRIPTIONS[category],
                category=category,
                starts_at_local=starts_at,
                sales_open_at_local=starts_at - timedelta(days=30),
            )
            event = await catalogue.create_event(SAMPLE_ORGANISER, draft)
            await catalogue.publish_event(SAMPLE_ORGANISER, event.id)
        return len(EVENTS)


async def add_sample_venue(database: Database, clock: Clock, organiser_id: UUID) -> None:
    """Give the sample organiser a place, so that they can create an event right away."""
    async with database.session() as session, session.begin():
        catalogue = _catalogue(session, clock)
        if not await catalogue.list_venues(organiser_id):
            await catalogue.add_venue(
                organiser_id, name="The Lily Pad", city="Pune", timezone=TIMEZONE
            )


def describe_accounts(now: float) -> str:
    lines = [
        f"  {account.email:<25}"
        + (
            sample_accounts.one_time_code(sample_accounts.OTP_KEY, now)
            if account.needs_code
            else ""
        )
        for account in sample_accounts.ACCOUNTS
    ]
    return "\n".join(
        [
            f"Sample accounts. The password is {sample_accounts.PASSWORD}, then the code if shown:",
            *(line.rstrip() for line in lines),
            'A code works once, for 30 seconds. Run "make seed" again for a new one.',
        ]
    )


async def main() -> None:
    # Read directly: the setting has a default, and forgetting it must not count as "local".
    if os.environ.get("AASAN_ENVIRONMENT") != "local":
        sys.exit("Sample data is only for the local setup. Nothing was added.")

    settings = load_settings(SeedSettings)
    clock = SystemClock()
    database = Database(str(settings.database_url))
    try:
        added = await add_sample_events(database, clock)
        async with httpx2.AsyncClient(timeout=30) as client:
            await sample_accounts.add_accounts(
                client,
                settings.oidc_internal_url,
                admin_password=settings.keycloak_admin_password.get_secret_value(),
            )
        organiser_id = await sample_accounts.approve_organiser(database)
        await add_sample_venue(database, clock, organiser_id)
    finally:
        await database.dispose()
    print(f"Added {added} sample events." if added else "The sample events are already there.")
    print(describe_accounts(system_time.time()))


if __name__ == "__main__":
    asyncio.run(main())
