from datetime import timedelta

import pytest
from pydantic import ValidationError

from aasan.shared.clock import Clock, SystemClock
from aasan.shared.paging import Page


def test_clock_is_always_utc() -> None:
    clock: Clock = SystemClock()

    assert clock.now().utcoffset() == timedelta(0)


def test_page_keeps_the_item_type() -> None:
    page = Page[int](items=[1, 2], page=1, page_size=12, total=2)

    assert page.model_dump() == {"items": [1, 2], "page": 1, "page_size": 12, "total": 2}
    with pytest.raises(ValidationError):
        Page[int].model_validate({"items": ["x"], "page": 1, "page_size": 12, "total": 1})
