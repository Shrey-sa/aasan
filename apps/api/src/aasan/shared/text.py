"""Text that people type, checked the same way everywhere."""

from typing import Annotated

from pydantic import AfterValidator, StringConstraints

# Hindi, Marathi and other scripts need these two invisible joiners.
ALLOWED_INVISIBLE = "\u200c\u200d"


def _one_plain_line(value: str) -> str:
    """Refuse line breaks, and invisible characters that can disguise a name."""
    if not all(letter.isprintable() or letter in ALLOWED_INVISIBLE for letter in value):
        raise ValueError("Use plain text, without hidden characters")
    return value


# Spaces at the ends are removed before the length is checked.
PlainLine = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_one_plain_line)
]


def _plain_lines(value: str) -> str:
    """The same for longer text, where line breaks are welcome."""
    value = value.replace("\r\n", "\n")
    for line in value.split("\n"):
        _one_plain_line(line)
    return value


PlainText = Annotated[str, StringConstraints(strip_whitespace=True), AfterValidator(_plain_lines)]
