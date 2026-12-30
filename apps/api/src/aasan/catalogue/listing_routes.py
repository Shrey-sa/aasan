"""Web addresses for browsing events. Open to everybody."""

import datetime as dt
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.catalogue.domain import Category, Event, EventFilters
from aasan.catalogue.listing import EventListingService
from aasan.shared.db import DbSession
from aasan.shared.local_time import LocalDateTime
from aasan.shared.paging import Page
from aasan.shared.text import PlainLine
from aasan.shared.web import DEFAULT_PAGE_SIZE, PageNumber, PageSize, errors

City = Annotated[PlainLine, Query(min_length=2, max_length=80)]


class PublicVenue(BaseModel):
    name: str
    city: str
    timezone: str


class EventSummary(BaseModel):
    """What fits on a card in the list."""

    id: UUID
    title: str
    category: Category
    venue: PublicVenue
    starts_at: datetime
    starts_at_local: LocalDateTime
    sales_open_at: datetime

    @classmethod
    def of(cls, event: Event) -> Self:
        venue = event.venue
        return cls(
            id=event.id,
            title=event.title,
            category=event.category,
            venue=PublicVenue(name=venue.name, city=venue.city, timezone=venue.timezone),
            starts_at=event.starts_at.astimezone(UTC),
            starts_at_local=event.starts_at_local,
            sales_open_at=event.sales_open_at.astimezone(UTC),
        )


class EventDetail(EventSummary):
    """What the event's own page adds."""

    description: str

    @classmethod
    def of(cls, event: Event) -> Self:
        return cls(**dict(EventSummary.of(event)), description=event.description)


class DayWithEvents(BaseModel):
    date: dt.date
    count: int


def _filters(
    city: City | None = None,
    category: Category | None = None,
    date: Annotated[dt.date | None, Query(description="The day at the venue")] = None,
) -> EventFilters:
    return EventFilters(city=city, category=category, on=date)


Filters = Annotated[EventFilters, Depends(_filters)]


def create_listing_router(
    *, listing_for: Callable[[AsyncSession], EventListingService]
) -> APIRouter:
    router = APIRouter(prefix="/events", tags=["events"])

    @router.get("", responses=errors(422))
    async def list_events(
        db: DbSession,
        filters: Filters,
        page: PageNumber = 1,
        page_size: PageSize = DEFAULT_PAGE_SIZE,
    ) -> Page[EventSummary]:
        """List events that have not started yet, soonest first."""
        found = await listing_for(db).list_published(filters, page=page, page_size=page_size)
        return Page(
            items=[EventSummary.of(event) for event in found.items],
            page=found.page,
            page_size=found.page_size,
            total=found.total,
        )

    @router.get("/days", responses=errors(422))
    async def list_days(db: DbSession, filters: Filters) -> list[DayWithEvents]:
        """List the coming days that have events, for the same filters except the date."""
        return [
            DayWithEvents(date=day.date, count=day.count)
            for day in await listing_for(db).list_days(filters)
        ]

    @router.get("/cities")
    async def list_cities(db: DbSession) -> list[str]:
        """List the cities that have coming events."""
        return await listing_for(db).list_cities()

    @router.get("/{event_id}", responses=errors(404, 422))
    async def get_event(db: DbSession, event_id: UUID) -> EventDetail:
        return EventDetail.of(await listing_for(db).get_published(event_id))

    return router
