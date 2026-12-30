"""Use cases for venues and events. No framework imports."""

from datetime import datetime
from uuid import UUID

from aasan.catalogue.domain import (
    CHANGEABLE_AFTER_PUBLISHING,
    Event,
    EventChanges,
    EventDetails,
    EventDraft,
    EventStatus,
    ImpossibleTime,
    Venue,
    already_published,
    check_sales_open_first,
    event_cancelled,
    event_in_past,
    event_locked,
    event_not_found,
    invalid,
    is_timezone,
    organiser_not_approved,
    to_utc,
)
from aasan.catalogue.ports import EventRepository, OrganiserDirectory, VenueRepository
from aasan.shared.clock import Clock
from aasan.shared.paging import Page


class CatalogueService:
    def __init__(
        self,
        *,
        organisers: OrganiserDirectory,
        venues: VenueRepository,
        events: EventRepository,
        clock: Clock,
    ) -> None:
        self._organisers = organisers
        self._venues = venues
        self._events = events
        self._clock = clock

    async def add_venue(self, user_id: UUID, *, name: str, city: str, timezone: str) -> Venue:
        organiser_id = await self._organiser_of(user_id)
        if not is_timezone(timezone):
            raise invalid("timezone", "Use a time zone such as Asia/Kolkata")
        return await self._venues.add(organiser_id, name=name, city=city, timezone=timezone)

    async def list_venues(self, user_id: UUID) -> list[Venue]:
        return await self._venues.list_all(await self._organiser_of(user_id))

    async def create_event(self, user_id: UUID, draft: EventDraft) -> Event:
        organiser_id = await self._organiser_of(user_id)
        return await self._events.add(organiser_id, await self._check(organiser_id, draft))

    async def get_own_event(self, user_id: UUID, event_id: UUID) -> Event:
        event = await self._events.get(await self._organiser_of(user_id), event_id)
        if event is None:
            raise event_not_found()
        return event

    async def list_own_events(self, user_id: UUID, *, page: int, page_size: int) -> Page[Event]:
        organiser_id = await self._organiser_of(user_id)
        items, total = await self._events.page(organiser_id, page=page, page_size=page_size)
        return Page(items=items, page=page, page_size=page_size, total=total)

    async def update_event(self, user_id: UUID, event_id: UUID, changes: EventChanges) -> Event:
        event = await self._lock_active(user_id, event_id)
        before = _as_draft(event)
        # Local times are kept as they are, so a move to another city keeps "7:30 pm".
        after = EventDraft.model_validate(before.model_dump() | changes.sent())

        if event.status is EventStatus.PUBLISHED and _changed(before, after) - (
            CHANGEABLE_AFTER_PUBLISHING
        ):
            raise event_locked()
        details = await self._check(event.organiser_id, after)
        return await self._events.save_details(event.organiser_id, event.id, details)

    async def publish_event(self, user_id: UUID, event_id: UUID) -> Event:
        event = await self._lock_active(user_id, event_id)
        if event.status is EventStatus.PUBLISHED:
            raise already_published()
        if event.starts_at <= self._clock.now():
            raise event_in_past()
        return await self._events.save_status(event.organiser_id, event.id, EventStatus.PUBLISHED)

    async def cancel_event(self, user_id: UUID, event_id: UUID) -> Event:
        event = await self._lock_active(user_id, event_id)
        return await self._events.save_status(event.organiser_id, event.id, EventStatus.CANCELLED)

    async def _organiser_of(self, user_id: UUID) -> UUID:
        organiser_id = await self._organisers.approved_organiser_for(user_id)
        if organiser_id is None:
            raise organiser_not_approved()
        return organiser_id

    async def _lock_active(self, user_id: UUID, event_id: UUID) -> Event:
        """Every change starts here: it must be yours, not cancelled, and one at a time."""
        event = await self._events.lock(await self._organiser_of(user_id), event_id)
        if event is None:
            raise event_not_found()
        if event.status is EventStatus.CANCELLED:
            raise event_cancelled()
        return event

    async def _check(self, organiser_id: UUID, draft: EventDraft) -> EventDetails:
        venue = await self._venues.get(organiser_id, draft.venue_id)
        if venue is None:
            raise invalid("venue_id", "Choose one of your own venues")
        starts_at = _in_utc("starts_at_local", draft.starts_at_local, venue)
        sales_open_at = _in_utc("sales_open_at_local", draft.sales_open_at_local, venue)
        check_sales_open_first(starts_at=starts_at, sales_open_at=sales_open_at)
        return EventDetails(
            venue_id=venue.id,
            title=draft.title,
            description=draft.description,
            category=draft.category,
            starts_at=starts_at,
            starts_on=draft.starts_at_local.date(),
            sales_open_at=sales_open_at,
        )


def _in_utc(field: str, local: datetime, venue: Venue) -> datetime:
    try:
        return to_utc(local, venue.timezone)
    except ImpossibleTime:
        raise invalid(field, f"This time does not exist in {venue.city}. Choose another") from None


def _as_draft(event: Event) -> EventDraft:
    return EventDraft(
        venue_id=event.venue.id,
        title=event.title,
        description=event.description,
        category=event.category,
        starts_at_local=event.starts_at_local,
        sales_open_at_local=event.sales_open_at_local,
    )


def _changed(before: EventDraft, after: EventDraft) -> set[str]:
    old, new = before.model_dump(), after.model_dump()
    return {name for name in old if old[name] != new[name]}
