"""The time on the clock at some place, which has no time zone of its own."""

from typing import Annotated

from pydantic import NaiveDatetime, WithJsonSchema

# Without this, the API description would promise a time zone. Clients would then
# convert a time that is already correct for the venue.
LocalDateTime = Annotated[
    NaiveDatetime,
    WithJsonSchema(
        {
            "type": "string",
            "pattern": r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?$",
            "description": "The time on the clock at the venue, without a time zone",
            "examples": ["2027-02-14T19:30:00"],
        }
    ),
]
