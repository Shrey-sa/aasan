"""What venues and events need from the outside world."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from aasan.catalogue.domain import Event, EventDay, EventDetails, EventFilters, EventStatus, Venue


class OrganiserDirectory(Protocol):
    """Answered by the identity module. The two meet only in main.py."""

    async def approved_organiser_for(self, user_id: UUID) -> UUID | None: ...


class VenueRepository(Protocol):
    async def add(self, organiser_id: UUID, *, name: str, city: str, timezone: str) -> Venue: ...

    async def get(self, organiser_id: UUID, venue_id: UUID) -> Venue | None: ...

    async def list_all(self, organiser_id: UUID) -> list[Venue]: ...


class EventRepository(Protocol):
    """Every method takes the organiser, so that nobody can reach an event without one."""

    async def add(self, organiser_id: UUID, details: EventDetails) -> Event: ...

    async def get(self, organiser_id: UUID, event_id: UUID) -> Event | None: ...

    async def lock(self, organiser_id: UUID, event_id: UUID) -> Event | None:
        """Read an event and make others wait until this request is finished."""
        ...

    async def save_details(
        self, organiser_id: UUID, event_id: UUID, details: EventDetails
    ) -> Event: ...

    async def save_status(
        self, organiser_id: UUID, event_id: UUID, status: EventStatus
    ) -> Event: ...

    async def page(
        self, organiser_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[Event], int]:
        """Return one page, newest first, and the total number."""
        ...


class PublishedEvents(Protocol):
    """What anybody may read. Kept apart, so that the public side cannot reach drafts."""

    async def get_published(self, event_id: UUID) -> Event | None: ...

    async def page_published(
        self, filters: EventFilters, *, starting_after: datetime, page: int, page_size: int
    ) -> tuple[list[Event], int]:
        """Return one page, soonest first, and the total number."""
        ...

    async def days(
        self, filters: EventFilters, *, starting_after: datetime, limit: int
    ) -> list[EventDay]:
        """Return the first days that have matching events."""
        ...

    async def cities(self, *, starting_after: datetime) -> list[str]:
        """Return each city with coming events once, in alphabetical order."""
        ...
