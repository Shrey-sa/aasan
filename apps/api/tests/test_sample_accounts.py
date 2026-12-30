import json

import httpx2
import pytest
from sqlalchemy import func, select

from aasan import sample_accounts
from aasan.identity.domain import OrganiserStatus
from aasan.identity.repository import (
    PostgresOrganiserRepository,
    PostgresUserRepository,
    organisers,
    users,
)
from aasan.shared.db import Database

KEYCLOAK = "http://keycloak:8080/realms/aasan"


@pytest.mark.parametrize(
    ("seconds", "code"),
    [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (20000000000, "353130")],
)
def test_one_time_code_matches_the_standard(seconds: int, code: str) -> None:
    """The examples of RFC 6238, shortened to the six digits that we use."""
    assert sample_accounts.one_time_code("12345678901234567890", seconds) == code


async def test_accounts_are_imported_as_keycloak_admin() -> None:
    asked: list[httpx2.Request] = []

    def keycloak(request: httpx2.Request) -> httpx2.Response:
        asked.append(request)
        if request.url.path == "/realms/master/protocol/openid-connect/token":
            return httpx2.Response(200, json={"access_token": "admin-token"})
        return httpx2.Response(200, json={"added": 3, "skipped": 0, "overwritten": 0})

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(keycloak)) as client:
        await sample_accounts.add_accounts(client, KEYCLOAK, admin_password="secret")

    sign_in, partial_import = asked
    assert b"password=secret" in sign_in.content
    assert str(partial_import.url) == "http://keycloak:8080/admin/realms/aasan/partialImport"
    assert partial_import.headers["Authorization"] == "Bearer admin-token"

    body = json.loads(partial_import.content)
    assert body["ifResourceExists"] == "SKIP"
    kinds = {
        user["username"]: ({c["type"] for c in user["credentials"]}, set(user["realmRoles"]))
        for user in body["users"]
    }
    # Organisers and admins must have a one-time code, as everywhere else.
    assert kinds == {
        "customer@aasan.example": ({"password"}, {"default-roles-aasan"}),
        "organiser@aasan.example": ({"password", "otp"}, {"default-roles-aasan", "organiser"}),
        "admin@aasan.example": ({"password", "otp"}, {"default-roles-aasan", "admin"}),
    }


async def test_import_stops_when_keycloak_refuses() -> None:
    refuse = httpx2.MockTransport(lambda _: httpx2.Response(401, json={"error": "invalid_grant"}))
    async with httpx2.AsyncClient(transport=refuse) as client:
        with pytest.raises(httpx2.HTTPStatusError):
            await sample_accounts.add_accounts(client, KEYCLOAK, admin_password="wrong")


async def test_sample_organiser_is_approved_once(database: Database) -> None:
    for _ in range(2):
        await sample_accounts.approve_organiser(database)

    async with database.session() as session:
        # The same ID as in Keycloak, so signing in finds this record.
        user_id = await PostgresUserRepository(session).save_from_sign_in(
            subject=str(sample_accounts.ORGANISER.id),
            email=sample_accounts.ORGANISER.email,
            display_name="Omar Organiser",
        )
        organiser = await PostgresOrganiserRepository(session).for_user(user_id)
        assert await session.scalar(select(func.count()).select_from(organisers)) == 1
        assert await session.scalar(select(func.count()).select_from(users)) == 2

    assert organiser is not None
    assert organiser.status is OrganiserStatus.APPROVED
