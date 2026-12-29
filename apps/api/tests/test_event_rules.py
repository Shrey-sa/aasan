"""The rules about time, tested without a web server or a database."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo, available_timezones

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aasan.catalogue.domain import ImpossibleTime, check_sales_open_first, is_timezone, to_utc
from aasan.shared.errors import AppError

TIMEZONES = st.sampled_from(sorted(name for name in available_timezones() if is_timezone(name)))
LOCAL_TIMES = st.datetimes(min_value=datetime(2000, 1, 1), max_value=datetime(2100, 1, 1))


def test_time_is_stored_in_utc() -> None:
    assert to_utc(datetime(2027, 2, 14, 19, 30), "Asia/Kolkata") == datetime(
        2027, 2, 14, 14, 0, tzinfo=UTC
    )


def test_impossible_local_time_is_rejected() -> None:
    """London's clocks jump from 01:00 to 02:00 on 28 March 2027."""
    with pytest.raises(ImpossibleTime):
        to_utc(datetime(2027, 3, 28, 1, 30), "Europe/London")


def test_repeated_local_time_means_the_first_one() -> None:
    """London has 01:30 twice on 31 October 2027. The first is still summer time."""
    assert to_utc(datetime(2027, 10, 31, 1, 30), "Europe/London") == datetime(
        2027, 10, 31, 0, 30, tzinfo=UTC
    )


@pytest.mark.parametrize("extreme", [datetime.min, datetime.max])
def test_time_beyond_the_calendar_is_rejected(extreme: datetime) -> None:
    for name in ("Asia/Kolkata", "America/New_York"):
        try:
            to_utc(extreme, name)
        except ImpossibleTime:
            return
    pytest.fail("One of these cannot be written in UTC")


@pytest.mark.parametrize(
    "name", ["", "Mumbai", "IST", "+05:30", "../../etc/passwd", "localtime", "Asia/kolkata"]
)
def test_unknown_timezone_is_not_accepted(name: str) -> None:
    assert not is_timezone(name)


@pytest.mark.parametrize("name", ["Asia/Kolkata", "Europe/London", "America/New_York", "UTC"])
def test_known_timezone_is_accepted(name: str) -> None:
    assert is_timezone(name)


@given(local=LOCAL_TIMES, timezone=TIMEZONES)
def test_possible_times_come_back_unchanged(local: datetime, timezone: str) -> None:
    try:
        stored = to_utc(local, timezone)
    except ImpossibleTime:
        return
    assert stored.astimezone(ZoneInfo(timezone)).replace(tzinfo=None, fold=0) == local


@given(starts=LOCAL_TIMES, sales=LOCAL_TIMES, timezone=TIMEZONES)
def test_valid_events_always_open_sales_first(
    starts: datetime, sales: datetime, timezone: str
) -> None:
    try:
        starts_at, sales_open_at = to_utc(starts, timezone), to_utc(sales, timezone)
        check_sales_open_first(starts_at=starts_at, sales_open_at=sales_open_at)
    except (ImpossibleTime, AppError):
        return
    assert sales_open_at < starts_at
