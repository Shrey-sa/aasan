"""Stores venues and events in PostgreSQL."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Column,
    ColumnElement,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    RowMapping,
    Select,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.catalogue.domain import (
    Category,
    Event,
    EventDay,
    EventDetails,
    EventFilters,
    EventStatus,
    Venue,
)
from aasan.shared.db import metadata

# organiser_id has no foreign key. Organisers belong to the identity module, and keeping
# the modules' tables apart lets us move one to its own database later.
venues = Table(
    "venues",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=func.gen_random_uuid()),
    Column("organiser_id", Uuid, nullable=False),
    Column("name", Text, nullable=False),
    Column("city", Text, nullable=False),
    Column("timezone", Text, nullable=False),
    # Lets an event refer to a venue and its owner together. It also finds an owner's venues.
    UniqueConstraint("organiser_id", "id", name="uq_venues_organiser_id_id"),
)

events = Table(
    "events",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=func.gen_random_uuid()),
    Column("organiser_id", Uuid, nullable=False),
    Column("venue_id", Uuid, nullable=False),
    Column("title", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("category", Text, nullable=False),
    Column("starts_at", DateTime(timezone=True), nullable=False),
    # The day on the calendar at the venue. Saved, because working it out here would need a
    # database that knows every time zone, and not every database does.
    Column("starts_on", Date, nullable=False),
    Column("sales_open_at", DateTime(timezone=True), nullable=False),
    Column("status", Text, nullable=False, server_default=EventStatus.DRAFT),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    # The database itself refuses an event at another organiser's venue.
    ForeignKeyConstraint(
        ["organiser_id", "venue_id"], ["venues.organiser_id", "venues.id"], name="fk_events_venue"
    ),
    CheckConstraint("sales_open_at < starts_at", name="sales_open_first"),
    CheckConstraint("status IN ('draft', 'published', 'cancelled')", name="status"),
    CheckConstraint(
        "category IN ('music', 'comedy', 'theatre', 'sports', 'workshop')", name="category"
    ),
    # Matches the organiser's own list, newest first.
    Index("ix_events_organiser_id_created_at_id", "organiser_id", "created_at", "id"),
)


_IS_PUBLISHED = events.c.status == EventStatus.PUBLISHED

_EVENTS_AND_VENUES = events.join(venues, venues.c.id == events.c.venue_id)


class PostgresVenueRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, organiser_id: UUID, *, name: str, city: str, timezone: str) -> Venue:
        rows = await self._session.execute(
            insert(venues)
            .values(organiser_id=organiser_id, name=name, city=city, timezone=timezone)
            .returning(*venues.c)
        )
        return Venue(**rows.mappings().one())

    async def get(self, organiser_id: UUID, venue_id: UUID) -> Venue | None:
        rows = await self._session.execute(
            select(venues).where(venues.c.organiser_id == organiser_id, venues.c.id == venue_id)
        )
        row = rows.mappings().one_or_none()
        return None if row is None else Venue(**row)

    async def list_all(self, organiser_id: UUID) -> list[Venue]:
        rows = await self._session.execute(
            select(venues)
            .where(venues.c.organiser_id == organiser_id)
            .order_by(venues.c.name, venues.c.id)
        )
        return [Venue(**row) for row in rows.mappings()]


class PostgresEventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, organiser_id: UUID, details: EventDetails) -> Event:
        event_id = await self._session.scalar(
            insert(events)
            .values(organiser_id=organiser_id, **_columns(details))
            .returning(events.c.id)
        )
        return await self._read_back(organiser_id, event_id)

    async def get(self, organiser_id: UUID, event_id: UUID) -> Event | None:
        return await self._find(_own_event(organiser_id, event_id))

    async def lock(self, organiser_id: UUID, event_id: UUID) -> Event | None:
        return await self._find(_own_event(organiser_id, event_id).with_for_update(of=events))

    async def save_details(
        self, organiser_id: UUID, event_id: UUID, details: EventDetails
    ) -> Event:
        return await self._change(organiser_id, event_id, _columns(details))

    async def save_status(self, organiser_id: UUID, event_id: UUID, status: EventStatus) -> Event:
        return await self._change(organiser_id, event_id, {"status": status})

    async def page(
        self, organiser_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[Event], int]:
        own = events.c.organiser_id == organiser_id
        total = await self._session.scalar(select(func.count()).select_from(events).where(own))
        rows = await self._session.execute(
            _with_venue()
            .where(own)
            .order_by(events.c.created_at.desc(), events.c.id.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return [_event(row) for row in rows.mappings()], total or 0

    async def _change(self, organiser_id: UUID, event_id: UUID, values: dict[str, Any]) -> Event:
        await self._session.execute(
            update(events)
            .where(events.c.organiser_id == organiser_id, events.c.id == event_id)
            .values(**values)
        )
        return await self._read_back(organiser_id, event_id)

    async def _read_back(self, organiser_id: UUID, event_id: UUID | None) -> Event:
        rows = await self._session.execute(_own_event(organiser_id, event_id))
        return _event(rows.mappings().one())

    async def _find(self, query: Select[Any]) -> Event | None:
        row = (await self._session.execute(query)).mappings().one_or_none()
        return None if row is None else _event(row)


class PostgresPublishedEvents:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_published(self, event_id: UUID) -> Event | None:
        rows = await self._session.execute(
            _with_venue().where(events.c.id == event_id, _IS_PUBLISHED)
        )
        row = rows.mappings().one_or_none()
        return None if row is None else _event(row)

    async def page_published(
        self, filters: EventFilters, *, starting_after: datetime, page: int, page_size: int
    ) -> tuple[list[Event], int]:
        matching = _with_venue().where(*_matching(filters, starting_after))
        total = await self._session.scalar(select(func.count()).select_from(matching.subquery()))
        rows = await self._session.execute(
            # The ID settles the order of events that start together. Without it, the
            # database may order them differently for each page.
            matching.order_by(events.c.starts_at, events.c.id)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return [_event(row) for row in rows.mappings()], total or 0

    async def days(
        self, filters: EventFilters, *, starting_after: datetime, limit: int
    ) -> list[EventDay]:
        rows = await self._session.execute(
            select(events.c.starts_on.label("date"), func.count().label("count"))
            .select_from(_EVENTS_AND_VENUES)
            .where(*_matching(filters, starting_after))
            .group_by(events.c.starts_on)
            .order_by(events.c.starts_on)
            .limit(limit)
        )
        return [EventDay(**row) for row in rows.mappings()]

    async def cities(self, *, starting_after: datetime) -> list[str]:
        # Organisers type the city, so "Mumbai" and "MUMBAI" are the same one. The
        # highest spelling is the one with small letters.
        same_city = func.lower(venues.c.city)
        names = await self._session.scalars(
            select(func.max(venues.c.city))
            .select_from(_EVENTS_AND_VENUES)
            .where(*_matching(EventFilters(), starting_after))
            .group_by(same_city)
            .order_by(same_city)
        )
        return list(names)


def _matching(filters: EventFilters, starting_after: datetime) -> list[ColumnElement[bool]]:
    """Published, still to come and what the customer asked for."""
    wanted: list[ColumnElement[bool]] = [_IS_PUBLISHED, events.c.starts_at > starting_after]
    if filters.city is not None:
        wanted.append(func.lower(venues.c.city) == func.lower(filters.city))
    if filters.category is not None:
        wanted.append(events.c.category == filters.category)
    if filters.on is not None:
        wanted.append(events.c.starts_on == filters.on)
    return wanted


def _columns(details: EventDetails) -> dict[str, Any]:
    return {
        "venue_id": details.venue_id,
        "title": details.title,
        "description": details.description,
        "category": details.category,
        "starts_at": details.starts_at,
        "starts_on": details.starts_on,
        "sales_open_at": details.sales_open_at,
    }


def _with_venue() -> Select[Any]:
    return select(
        events,
        venues.c.name.label("venue_name"),
        venues.c.city.label("venue_city"),
        venues.c.timezone.label("venue_timezone"),
    ).select_from(_EVENTS_AND_VENUES)


def _own_event(organiser_id: UUID, event_id: UUID | None) -> Select[Any]:
    return _with_venue().where(events.c.organiser_id == organiser_id, events.c.id == event_id)


def _event(row: RowMapping) -> Event:
    return Event(
        id=row["id"],
        organiser_id=row["organiser_id"],
        venue=Venue(
            id=row["venue_id"],
            organiser_id=row["organiser_id"],
            name=row["venue_name"],
            city=row["venue_city"],
            timezone=row["venue_timezone"],
        ),
        title=row["title"],
        description=row["description"],
        category=Category(row["category"]),
        starts_at=row["starts_at"],
        sales_open_at=row["sales_open_at"],
        status=EventStatus(row["status"]),
        created_at=row["created_at"],
    )
