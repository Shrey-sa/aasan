"""Accounts for trying Aasan out, one for each kind of person. For the local setup only.

Everything here is public on purpose, so ``seed.py`` refuses to run anywhere else.
"""

import hmac
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx2

from aasan.identity.domain import OrganiserStatus, Role
from aasan.identity.organisers import OrganiserService
from aasan.identity.repository import PostgresOrganiserRepository, PostgresUserRepository
from aasan.shared.audit_repository import PostgresAuditLog
from aasan.shared.db import Database

PASSWORD = "local-only-password"  # noqa: S105 - meant to be known
OTP_KEY = "aasan-sample-accounts"
CODE_SECONDS = 30


@dataclass(frozen=True)
class SampleAccount:
    # Always the same, so our own records still belong to it after "make down",
    # when Keycloak forgets every account.
    id: UUID
    first_name: str
    role: Role

    @property
    def email(self) -> str:
        return f"{self.role}@aasan.example"

    @property
    def display_name(self) -> str:
        return f"{self.first_name} {self.role.capitalize()}"

    @property
    def needs_code(self) -> bool:
        return self.role is not Role.CUSTOMER


CUSTOMER = SampleAccount(UUID("5a3b1e00-0000-4000-8000-0000000000c1"), "Chitra", Role.CUSTOMER)
ORGANISER = SampleAccount(UUID("5a3b1e00-0000-4000-8000-0000000000c2"), "Omar", Role.ORGANISER)
ADMIN = SampleAccount(UUID("5a3b1e00-0000-4000-8000-0000000000c3"), "Anita", Role.ADMIN)
ACCOUNTS = (CUSTOMER, ORGANISER, ADMIN)


def one_time_code(key: str, seconds: float) -> str:
    """What an authenticator app would show at this moment (RFC 6238)."""
    step = int(seconds) // CODE_SECONDS
    digest = hmac.digest(key.encode(), step.to_bytes(8), "sha1")
    start = digest[-1] & 0x0F
    number = int.from_bytes(digest[start : start + 4]) & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


async def add_accounts(client: httpx2.AsyncClient, realm_url: str, *, admin_password: str) -> None:
    """Import the accounts. Those that exist already stay as they are."""
    server, _, realm = realm_url.rpartition("/realms/")
    # The API itself may only give people roles. An import needs Keycloak's own admin.
    answer = await client.post(
        f"{server}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": "admin",
            "password": admin_password,
        },
    )
    answer.raise_for_status()
    imported = await client.post(
        f"{server}/admin/realms/{realm}/partialImport",
        headers={"Authorization": f"Bearer {answer.json()['access_token']}"},
        json={"ifResourceExists": "SKIP", "users": [_for_keycloak(one) for one in ACCOUNTS]},
    )
    imported.raise_for_status()


def _for_keycloak(account: SampleAccount) -> dict[str, Any]:
    credentials: list[dict[str, Any]] = [{"type": "password", "value": PASSWORD}]
    if account.needs_code:
        settings = f'"digits":6,"counter":0,"period":{CODE_SECONDS},"algorithm":"HmacSHA1"'
        credentials.append(
            {
                "type": "otp",
                "userLabel": "make seed",
                "secretData": f'{{"value":"{OTP_KEY}"}}',
                "credentialData": f'{{"subType":"totp",{settings}}}',
            }
        )
    return {
        "id": str(account.id),
        "username": account.email,
        "email": account.email,
        "firstName": account.first_name,
        "lastName": account.role.capitalize(),
        "enabled": True,
        "credentials": credentials,
        "realmRoles": sorted({"default-roles-aasan", account.role} - {Role.CUSTOMER}),
    }


class NothingToDo:
    """The import gives the role already, and nobody has signed in with a new account."""

    async def grant_role(self, subject: str, role: Role) -> None:
        pass

    async def sign_out_everywhere(self, user_id: UUID) -> None:
        pass


async def approve_organiser(database: Database) -> UUID:
    """Let the sample admin approve the sample organiser, by the normal rules."""
    async with database.session() as session, session.begin():
        users = PostgresUserRepository(session)
        admin_id, user_id = [
            await users.save_from_sign_in(
                subject=str(account.id), email=account.email, display_name=account.display_name
            )
            for account in (ADMIN, ORGANISER)
        ]
        service = OrganiserService(
            organisers=PostgresOrganiserRepository(session),
            roles=NothingToDo(),
            sessions=NothingToDo(),
            audit=PostgresAuditLog(session),
        )
        organiser = await service.for_user(user_id) or await service.apply(user_id, "Blue Frog")
        if organiser.status is OrganiserStatus.PENDING:
            await service.approve(admin_id, organiser.id)
        return organiser.id
