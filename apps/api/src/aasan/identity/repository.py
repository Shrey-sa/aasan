"""Stores users and organisers in PostgreSQL."""

from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    RowMapping,
    Select,
    Table,
    Text,
    Uuid,
    func,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.identity.domain import Applicant, Organiser, OrganiserStatus
from aasan.shared.db import metadata

users = Table(
    "users",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=func.gen_random_uuid()),
    Column("keycloak_subject", Text, nullable=False, unique=True),
    Column("email", Text, nullable=False),
    Column("display_name", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)

organisers = Table(
    "organisers",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=func.gen_random_uuid()),
    Column("name", Text, nullable=False),
    Column("status", Text, nullable=False, server_default=OrganiserStatus.PENDING),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("decided_by", Uuid, ForeignKey("users.id")),
    Column("decided_at", DateTime(timezone=True)),
    Column("decision_reason", Text),
    CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="status"),
    CheckConstraint(
        "(status = 'pending') = (decided_at IS NULL)"
        " AND (decided_at IS NULL) = (decided_by IS NULL)",
        name="decision",
    ),
    # Matches the review list: one status, oldest first.
    Index("ix_organisers_status_created_at_id", "status", "created_at", "id"),
)

organiser_members = Table(
    "organiser_members",
    metadata,
    Column("organiser_id", Uuid, ForeignKey("organisers.id"), primary_key=True),
    # Unique, so that a person belongs to one organiser.
    Column("user_id", Uuid, ForeignKey("users.id"), primary_key=True, unique=True),
)


class PostgresUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_from_sign_in(self, *, subject: str, email: str, display_name: str) -> UUID:
        # One statement, so two first sign-ins at the same moment still make one user.
        details = {"email": email, "display_name": display_name}
        statement = (
            insert(users)
            .values(keycloak_subject=subject, **details)
            .on_conflict_do_update(index_elements=[users.c.keycloak_subject], set_=details)
            .returning(users.c.id)
        )
        user_id: UUID = (await self._session.execute(statement)).scalar_one()
        return user_id


class PostgresOrganiserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, user_id: UUID, name: str) -> Organiser | None:
        # A savepoint, so that a second application leaves nothing behind.
        async with self._session.begin_nested() as savepoint:
            organiser_id = await self._session.scalar(
                insert(organisers).values(name=name).returning(organisers.c.id)
            )
            joined = await self._session.scalar(
                insert(organiser_members)
                .values(organiser_id=organiser_id, user_id=user_id)
                .on_conflict_do_nothing(index_elements=[organiser_members.c.user_id])
                .returning(organiser_members.c.user_id)
            )
            if joined is None:
                await savepoint.rollback()
                return None
        return await self._get(organisers.c.id == organiser_id)

    async def for_user(self, user_id: UUID) -> Organiser | None:
        return await self._find(_with_applicant().where(organiser_members.c.user_id == user_id))

    async def lock(self, organiser_id: UUID) -> Organiser | None:
        return await self._find(
            _with_applicant().where(organisers.c.id == organiser_id).with_for_update(of=organisers)
        )

    async def reopen(self, organiser_id: UUID, *, name: str) -> Organiser:
        return await self._change(
            organiser_id,
            name=name,
            status=OrganiserStatus.PENDING,
            decided_by=None,
            decided_at=None,
            decision_reason=None,
        )

    async def decide(
        self, organiser_id: UUID, *, status: OrganiserStatus, by: UUID, reason: str | None
    ) -> Organiser:
        return await self._change(
            organiser_id,
            status=status,
            decided_by=by,
            decided_at=func.now(),
            decision_reason=reason,
        )

    async def page(
        self, status: OrganiserStatus, *, page: int, page_size: int
    ) -> tuple[list[Organiser], int]:
        matching = organisers.c.status == status
        total = await self._session.scalar(
            select(func.count()).select_from(organisers).where(matching)
        )
        rows = await self._session.execute(
            _with_applicant()
            .where(matching)
            .order_by(organisers.c.created_at, organisers.c.id)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        return [_organiser(row) for row in rows.mappings()], total or 0

    async def _change(self, organiser_id: UUID, **values: Any) -> Organiser:
        await self._session.execute(
            update(organisers).where(organisers.c.id == organiser_id).values(**values)
        )
        return await self._get(organisers.c.id == organiser_id)

    async def _get(self, condition: Any) -> Organiser:
        rows = await self._session.execute(_with_applicant().where(condition))
        return _organiser(rows.mappings().one())

    async def _find(self, query: Select[Any]) -> Organiser | None:
        row = (await self._session.execute(query)).mappings().one_or_none()
        return None if row is None else _organiser(row)


def _with_applicant() -> Select[Any]:
    return (
        select(
            organisers.c.id,
            organisers.c.name,
            organisers.c.status,
            organisers.c.created_at,
            organisers.c.decision_reason,
            users.c.id.label("user_id"),
            users.c.keycloak_subject,
            users.c.email,
            users.c.display_name,
        )
        .join(organiser_members, organiser_members.c.organiser_id == organisers.c.id)
        .join(users, users.c.id == organiser_members.c.user_id)
    )


def _organiser(row: RowMapping) -> Organiser:
    return Organiser(
        id=row["id"],
        name=row["name"],
        status=OrganiserStatus(row["status"]),
        created_at=row["created_at"],
        decision_reason=row["decision_reason"],
        applicant=Applicant(
            user_id=row["user_id"],
            subject=row["keycloak_subject"],
            email=row["email"],
            display_name=row["display_name"],
        ),
    )
