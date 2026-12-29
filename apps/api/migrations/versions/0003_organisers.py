"""Add organisers, their members and the decision on each application."""

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "organisers",
        sa.Column("id", sa.Uuid, nullable=False, server_default=sa.func.gen_random_uuid()),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False, server_default="pending"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("decided_by", sa.Uuid),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_reason", sa.Text),
        sa.PrimaryKeyConstraint("id", name="pk_organisers"),
        sa.ForeignKeyConstraint(
            ["decided_by"], ["users.id"], name="fk_organisers_decided_by_users"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name=op.f("ck_organisers_status")
        ),
        sa.CheckConstraint(
            "(status = 'pending') = (decided_at IS NULL)"
            " AND (decided_at IS NULL) = (decided_by IS NULL)",
            name=op.f("ck_organisers_decision"),
        ),
    )
    op.create_index(
        "ix_organisers_status_created_at_id", "organisers", ["status", "created_at", "id"]
    )
    op.create_table(
        "organiser_members",
        sa.Column("organiser_id", sa.Uuid, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.PrimaryKeyConstraint("organiser_id", "user_id", name="pk_organiser_members"),
        sa.UniqueConstraint("user_id", name="uq_organiser_members_user_id"),
        sa.ForeignKeyConstraint(
            ["organiser_id"], ["organisers.id"], name="fk_organiser_members_organiser_id_organisers"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_organiser_members_user_id_users"
        ),
    )


def downgrade() -> None:
    op.drop_table("organiser_members")
    op.drop_table("organisers")
