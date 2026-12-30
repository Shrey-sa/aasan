"""Save the day of each event on the calendar at its venue."""

from zoneinfo import ZoneInfo

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | None = None
depends_on: str | None = None

events = sa.table(
    "events", sa.column("id"), sa.column("venue_id"), sa.column("starts_at"), sa.column("starts_on")
)
venues = sa.table("venues", sa.column("id"), sa.column("timezone"))


def upgrade() -> None:
    op.add_column("events", sa.Column("starts_on", sa.Date))

    # Worked out here and not in SQL, because the database may not know every time zone.
    connection = op.get_bind()
    rows = connection.execute(
        sa.select(events.c.id, events.c.starts_at, venues.c.timezone).select_from(
            events.join(venues, venues.c.id == events.c.venue_id)
        )
    ).all()
    for event_id, starts_at, timezone in rows:
        day = starts_at.astimezone(ZoneInfo(timezone)).date()
        connection.execute(events.update().where(events.c.id == event_id).values(starts_on=day))

    op.alter_column("events", "starts_on", nullable=False)


def downgrade() -> None:
    op.drop_column("events", "starts_on")
