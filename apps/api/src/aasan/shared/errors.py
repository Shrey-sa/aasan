"""The error that business code raises. Knows nothing about the web framework."""


class AppError(Exception):
    """A problem the user should be told about.

    The code never changes once released, because clients rely on it.
    The message is written for people and may be reworded.
    """

    def __init__(
        self, code: str, status: int, message: str, fields: dict[str, str] | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status = status
        self.message = message
        self.fields = fields
