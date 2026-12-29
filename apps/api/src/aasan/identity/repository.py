"""Stores users in PostgreSQL."""

from uuid import UUID

from sqlalchemy import Column, DateTime, Table, Text, Uuid, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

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
