"""The record of who did what. Business code depends on this interface only."""

from typing import Protocol
from uuid import UUID


class AuditLog(Protocol):
    async def record(
        self,
        *,
        actor_id: UUID,
        action: str,
        subject_type: str,
        subject_id: UUID,
        details: dict[str, str],
    ) -> None:
        """Add an entry that is saved, or undone, together with the change it describes."""
        ...
