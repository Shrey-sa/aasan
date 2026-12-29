"""Web addresses for browsing events. Open to everybody."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Query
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


def create_listing_router(
    *, listing_for: Callable[[AsyncSession], EventListingService]
) -> APIRouter:
    router = APIRouter(prefix="/events", tags=["events"])

    @router.get("", responses=errors(422))
    async def list_events(
        db: DbSession,
        city: City | None = None,
        category: Category | None = None,
        page: PageNumber = 1,
        page_size: PageSize = DEFAULT_PAGE_SIZE,
    ) -> Page[EventSummary]:
        """List events that have not started yet, soonest first."""
        found = await listing_for(db).list_published(
            EventFilters(city=city, category=category), page=page, page_size=page_size
        )
        return Page(
            items=[EventSummary.of(event) for event in found.items],
            page=found.page,
            page_size=found.page_size,
            total=found.total,
        )

    @router.get("/{event_id}", responses=errors(404, 422))
    async def get_event(db: DbSession, event_id: UUID) -> EventDetail:
        return EventDetail.of(await listing_for(db).get_published(event_id))

    return router
