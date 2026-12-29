"""Text that people type, checked the same way everywhere."""

from typing import Annotated

from pydantic import AfterValidator, StringConstraints

# Hindi, Marathi and other scripts need these two invisible joiners.
ALLOWED_INVISIBLE = "\u200c\u200d"


def _one_plain_line(value: str) -> str:
    """Refuse line breaks, and invisible characters that can disguise a name."""
    if not all(letter.isprintable() or letter in ALLOWED_INVISIBLE for letter in value):
        raise ValueError("Use one line of plain text")
    return value


# Spaces at the ends are removed before the length is checked.
PlainLine = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_one_plain_line)
]
