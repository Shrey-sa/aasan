"""Web addresses for organisers' venues and events. HTTP only."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.catalogue.domain import (
    Category,
    Event,
    EventChanges,
    EventDraft,
    EventStatus,
    Venue,
)
from aasan.catalogue.service import CatalogueService
from aasan.shared.db import DbSession
from aasan.shared.local_time import LocalDateTime
from aasan.shared.paging import Page
from aasan.shared.text import PlainLine
from aasan.shared.web import DEFAULT_PAGE_SIZE, PageNumber, PageSize, errors


class NewVenue(BaseModel):
    name: PlainLine = Field(min_length=2, max_length=120)
    city: PlainLine = Field(min_length=2, max_length=80)
    timezone: str


class VenueDetails(BaseModel):
    id: UUID
    name: str
    city: str
    timezone: str

    @classmethod
    def of(cls, venue: Venue) -> Self:
        return cls(id=venue.id, name=venue.name, city=venue.city, timezone=venue.timezone)


class OwnEvent(BaseModel):
    """An event as its organiser sees it, with each time in UTC and as at the venue."""

    id: UUID
    title: str
    description: str
    category: Category
    status: EventStatus
    venue: VenueDetails
    starts_at: datetime
    starts_at_local: LocalDateTime
    sales_open_at: datetime
    sales_open_at_local: LocalDateTime
    created_at: datetime

    @classmethod
    def of(cls, event: Event) -> Self:
        return cls(
            id=event.id,
            title=event.title,
            description=event.description,
            category=event.category,
            status=event.status,
            venue=VenueDetails.of(event.venue),
            starts_at=event.starts_at.astimezone(UTC),
            starts_at_local=event.starts_at_local,
            sales_open_at=event.sales_open_at.astimezone(UTC),
            sales_open_at_local=event.sales_open_at_local,
            created_at=event.created_at.astimezone(UTC),
        )


def create_catalogue_router(
    *,
    catalogue_for: Callable[[AsyncSession], CatalogueService],
    current_user_id: Callable[..., Awaitable[UUID]],
) -> APIRouter:
    # Every route here needs an approved organiser. 503 means that sign-in cannot be checked.
    router = APIRouter(
        prefix="/organiser", tags=["organiser events"], responses=errors(401, 403, 503)
    )
    UserId = Annotated[UUID, Depends(current_user_id)]  # noqa: N806

    @router.post("/venues", status_code=201, responses=errors(400, 422))
    async def add_venue(db: DbSession, user_id: UserId, venue: NewVenue) -> VenueDetails:
        added = await catalogue_for(db).add_venue(
            user_id, name=venue.name, city=venue.city, timezone=venue.timezone
        )
        return VenueDetails.of(added)

    @router.get("/venues")
    async def list_venues(db: DbSession, user_id: UserId) -> list[VenueDetails]:
        return [VenueDetails.of(venue) for venue in await catalogue_for(db).list_venues(user_id)]

    @router.post("/events", status_code=201, responses=errors(400, 422))
    async def create_event(db: DbSession, user_id: UserId, draft: EventDraft) -> OwnEvent:
        return OwnEvent.of(await catalogue_for(db).create_event(user_id, draft))

    @router.get("/events", responses=errors(422))
    async def list_events(
        db: DbSession,
        user_id: UserId,
        page: PageNumber = 1,
        page_size: PageSize = DEFAULT_PAGE_SIZE,
    ) -> Page[OwnEvent]:
        """List your own events, newest first."""
        found = await catalogue_for(db).list_own_events(user_id, page=page, page_size=page_size)
        return Page(
            items=[OwnEvent.of(event) for event in found.items],
            page=found.page,
            page_size=found.page_size,
            total=found.total,
        )

    @router.get("/events/{event_id}", responses=errors(404, 422))
    async def get_event(db: DbSession, user_id: UserId, event_id: UUID) -> OwnEvent:
        return OwnEvent.of(await catalogue_for(db).get_own_event(user_id, event_id))

    @router.patch("/events/{event_id}", responses=errors(400, 404, 409, 422))
    async def update_event(
        db: DbSession, user_id: UserId, event_id: UUID, changes: EventChanges
    ) -> OwnEvent:
        """Change a draft, or the title and description of a published event."""
        return OwnEvent.of(await catalogue_for(db).update_event(user_id, event_id, changes))

    @router.post("/events/{event_id}/publish", responses=errors(404, 409, 422))
    async def publish_event(db: DbSession, user_id: UserId, event_id: UUID) -> OwnEvent:
        return OwnEvent.of(await catalogue_for(db).publish_event(user_id, event_id))

    @router.post("/events/{event_id}/cancel", responses=errors(404, 409, 422))
    async def cancel_event(db: DbSession, user_id: UserId, event_id: UUID) -> OwnEvent:
        """Cancel an event. This cannot be undone."""
        return OwnEvent.of(await catalogue_for(db).cancel_event(user_id, event_id))

    return router
