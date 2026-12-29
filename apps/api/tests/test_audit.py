from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from aasan.shared.audit import AuditLog
from aasan.shared.audit_repository import PostgresAuditLog
from aasan.shared.db import Database


async def test_audit_entry_is_saved(database: Database) -> None:
    actor, subject = uuid4(), uuid4()

    async with database.session() as session, session.begin():
        audit: AuditLog = PostgresAuditLog(session)
        await audit.record(
            actor_id=actor,
            action="organiser.approved",
            subject_type="organiser",
            subject_id=subject,
            details={"name": "Blue Frog"},
        )

    async with database.session() as session:
        row = (await session.execute(text("SELECT * FROM audit_logs"))).mappings().one()
    assert (row["actor_user_id"], row["subject_id"]) == (actor, subject)
    assert (row["action"], row["subject_type"]) == ("organiser.approved", "organiser")
    assert row["details"] == {"name": "Blue Frog"}
    assert row["created_at"].tzinfo is not None


@pytest.mark.parametrize(
    "change",
    ["UPDATE audit_logs SET action = 'x'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"],
)
async def test_audit_rows_cannot_change(database: Database, change: str) -> None:
    async with database.session() as session, session.begin():
        await PostgresAuditLog(session).record(
            actor_id=uuid4(), action="a", subject_type="b", subject_id=uuid4(), details={}
        )

    async with database.session() as session:
        with pytest.raises(DBAPIError, match="audit_logs can only be added to"):
            await session.execute(text(change))
