"""Rules about venues, events and time. No framework imports."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from functools import cache
from uuid import UUID
from zoneinfo import ZoneInfo, available_timezones

from pydantic import BaseModel, ConfigDict, Field, field_validator

from aasan.shared.errors import AppError
from aasan.shared.local_time import LocalDateTime
from aasan.shared.text import PlainLine, PlainText


class Category(StrEnum):
    MUSIC = "music"
    COMEDY = "comedy"
    THEATRE = "theatre"
    SPORTS = "sports"
    WORKSHOP = "workshop"


class EventStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Venue:
    id: UUID
    organiser_id: UUID
    name: str
    city: str
    timezone: str


@dataclass(frozen=True)
class Event:
    id: UUID
    organiser_id: UUID
    venue: Venue
    title: str
    description: str
    category: Category
    starts_at: datetime
    sales_open_at: datetime
    status: EventStatus
    created_at: datetime

    @property
    def starts_at_local(self) -> datetime:
        return to_local(self.starts_at, self.venue.timezone)

    @property
    def sales_open_at_local(self) -> datetime:
        return to_local(self.sales_open_at, self.venue.timezone)


class EventDraft(BaseModel):
    """What an organiser fills in. Times are those on the clock at the venue."""

    model_config = ConfigDict(extra="forbid")

    venue_id: UUID
    title: PlainLine = Field(min_length=3, max_length=120)
    description: PlainText = Field(max_length=5000)
    category: Category
    starts_at_local: LocalDateTime
    sales_open_at_local: LocalDateTime


class EventChanges(BaseModel):
    """Any of the same fields. Only those that were sent count: see ``sent``."""

    model_config = ConfigDict(extra="forbid")

    venue_id: UUID | None = None
    title: PlainLine | None = Field(default=None, min_length=3, max_length=120)
    description: PlainText | None = Field(default=None, max_length=5000)
    category: Category | None = None
    starts_at_local: LocalDateTime | None = None
    sales_open_at_local: LocalDateTime | None = None

    @field_validator("*", mode="before")
    @classmethod
    def _nothing_can_be_emptied(cls, value: object) -> object:
        if value is None:
            raise ValueError("Give a value, or leave this out")
        return value

    def sent(self) -> dict[str, object]:
        return self.model_dump(exclude_unset=True)


@dataclass(frozen=True)
class EventDetails:
    """A checked draft, with its times in UTC, ready to be saved."""

    venue_id: UUID
    title: str
    description: str
    category: Category
    starts_at: datetime
    starts_on: date  # The day on the calendar at the venue.
    sales_open_at: datetime


@dataclass(frozen=True)
class EventFilters:
    """What a customer is looking for. Nothing chosen means everything."""

    city: str | None = None
    category: Category | None = None
    on: date | None = None  # The day on the calendar at the venue.


@dataclass(frozen=True)
class EventDay:
    """A day on which something happens, for the strip of dates above the list."""

    date: date
    count: int


# Once people can see an event, only these may change.
CHANGEABLE_AFTER_PUBLISHING = frozenset({"title", "description"})


class ImpossibleTime(ValueError):  # noqa: N818 - reads as a fact about the time
    """This time never appears on the clock at that place."""


@cache
def _timezones() -> frozenset[str]:
    # The full list also holds a few files that are not places, such as "localtime".
    return frozenset(name for name in available_timezones() if "/" in name or name == "UTC")


def is_timezone(name: str) -> bool:
    return name in _timezones()


def to_utc(local: datetime, timezone: str) -> datetime:
    """Turn the time on the clock at a place into UTC.

    When clocks go back, one hour happens twice. We take the first.
    When clocks go forward, one hour never happens, so it is refused.
    """
    try:
        moment = local.replace(tzinfo=ZoneInfo(timezone), fold=0).astimezone(UTC)
        if to_local(moment, timezone) != local:
            raise ImpossibleTime
    except OverflowError:
        raise ImpossibleTime from None
    return moment


def to_local(moment: datetime, timezone: str) -> datetime:
    return moment.astimezone(ZoneInfo(timezone)).replace(tzinfo=None, fold=0)


def check_sales_open_first(*, starts_at: datetime, sales_open_at: datetime) -> None:
    if sales_open_at >= starts_at:
        raise invalid("sales_open_at_local", "Sales must open before the event starts")


def invalid(field: str, problem: str) -> AppError:
    return AppError("invalid_input", 422, "Some of the details are not valid.", {field: problem})


def organiser_not_approved() -> AppError:
    return AppError("organiser_not_approved", 403, "Only approved organisers can do this.")


def event_not_found() -> AppError:
    """Also the answer for another organiser's event, so that nobody learns it exists."""
    return AppError("not_found", 404, "This event does not exist.")


def event_cancelled() -> AppError:
    return AppError("event_cancelled", 409, "This event was cancelled, which cannot be undone.")


def already_published() -> AppError:
    return AppError("already_published", 409, "This event is already published.")


def event_in_past() -> AppError:
    return AppError("event_in_past", 409, "This event has already started. Choose a later time.")


def event_locked() -> AppError:
    return AppError(
        "event_locked", 409, "After publishing, only the title and description can change."
    )
