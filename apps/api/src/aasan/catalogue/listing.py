"""What everybody may see: published events. No framework imports, and no sign-in."""

from uuid import UUID

from aasan.catalogue.domain import Event, EventFilters, event_not_found
from aasan.catalogue.ports import PublishedEvents
from aasan.shared.clock import Clock
from aasan.shared.paging import Page


class EventListingService:
    def __init__(self, *, events: PublishedEvents, clock: Clock) -> None:
        self._events = events
        self._clock = clock

    async def list_published(
        self, filters: EventFilters, *, page: int, page_size: int
    ) -> Page[Event]:
        """List events that have not started yet, soonest first."""
        items, total = await self._events.page_published(
            filters, starting_after=self._clock.now(), page=page, page_size=page_size
        )
        return Page(items=items, page=page, page_size=page_size, total=total)

    async def get_published(self, event_id: UUID) -> Event:
        """Past events are included, so that old links keep working."""
        event = await self._events.get_published(event_id)
        if event is None:
            raise event_not_found()
        return event
