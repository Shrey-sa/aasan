import asyncio
from typing import Any
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import text

from aasan.identity.organisers import OrganiserService
from aasan.identity.repository import PostgresOrganiserRepository
from aasan.shared.audit_repository import PostgresAuditLog
from aasan.shared.db import Database
from tests.conftest import new_browser
from tests.fake_keycloak import FakeKeycloak
from tests.signing_in import ME, outcome, sign_in

APPLY = "/api/v1/organisers"
REVIEW = "/api/v1/admin/organisers"


class Person:
    """Somebody with their own browser, already signed in."""

    def __init__(self, browser: httpx2.AsyncClient, csrf_token: str, subject: str) -> None:
        self.browser = browser
        self.subject = subject
        self._headers = {"X-CSRF-Token": csrf_token}

    async def post(self, path: str, body: Any = None) -> httpx2.Response:
        return await self.browser.post(path, json=body, headers=self._headers)

    async def get(self, path: str, **query: Any) -> httpx2.Response:
        return await self.browser.get(path, params=query)

    async def me(self) -> dict[str, Any]:
        response = await self.browser.get(ME)
        assert response.status_code == 200
        body: dict[str, Any] = response.json()
        return body


async def arrive(app: FastAPI, keycloak: FakeKeycloak, name: str, *roles: str) -> Person:
    browser, subject = new_browser(app), name.lower()
    token = await sign_in(
        browser,
        keycloak,
        subject=subject,
        email=f"{subject}@example.com",
        name=name,
        roles=("customer", *roles),
    )
    return Person(browser, token, subject)


@pytest.fixture
async def ravi(app: FastAPI, keycloak: FakeKeycloak) -> Person:
    return await arrive(app, keycloak, "Ravi")


@pytest.fixture
async def admin(app: FastAPI, keycloak: FakeKeycloak) -> Person:
    return await arrive(app, keycloak, "Admin", "admin")


async def apply(person: Person, name: str = "Blue Frog") -> str:
    response = await person.post(APPLY, {"name": name})
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


async def audit_rows(database: Database) -> list[dict[str, Any]]:
    async with database.session() as session:
        rows = await session.execute(text("SELECT * FROM audit_logs ORDER BY id"))
        return [dict(row) for row in rows.mappings()]


async def test_application_starts_pending(ravi: Person) -> None:
    assert (await ravi.me())["organiser"] is None

    response = await ravi.post(APPLY, {"name": "  Blue Frog  "})

    assert response.status_code == 201
    body = response.json()
    assert (body["name"], body["status"], body["decision_reason"]) == ("Blue Frog", "pending", None)
    assert (await ravi.me())["organiser"] == body


async def test_application_needs_sign_in_and_csrf(client: httpx2.AsyncClient, ravi: Person) -> None:
    assert outcome(await client.post(APPLY, json={"name": "Blue Frog"})) == (401, "not_signed_in")
    forged = await ravi.browser.post(APPLY, json={"name": "Blue Frog"})
    assert outcome(forged) == (403, "csrf_failed")


@pytest.mark.parametrize("name", ["", "  ab  ", "x" * 101, "Blue\nFrog", "Blue\u202eFrog"])
async def test_application_name_is_checked(ravi: Person, name: str) -> None:
    response = await ravi.post(APPLY, {"name": name})

    assert outcome(response) == (422, "invalid_input")
    assert set(response.json()["error"]["fields"]) == {"name"}


@pytest.mark.parametrize("name", ["नीला मेंढक", "क्\u200dषितिज", "Café Zürich"])
async def test_names_in_other_scripts_are_welcome(ravi: Person, name: str) -> None:
    await apply(ravi, name)
    assert (await ravi.me())["organiser"]["name"] == name


async def test_second_application_is_rejected(ravi: Person) -> None:
    await apply(ravi)

    assert outcome(await ravi.post(APPLY, {"name": "Another"})) == (409, "already_applied")


async def test_double_click_makes_one_application(ravi: Person, admin: Person) -> None:
    responses = await asyncio.gather(*[ravi.post(APPLY, {"name": "Blue Frog"}) for _ in range(4)])

    assert sorted(response.status_code for response in responses) == [201, 409, 409, 409]
    assert (await admin.get(REVIEW)).json()["total"] == 1


async def test_only_admins_can_review(ravi: Person) -> None:
    organiser_id = await apply(ravi)

    assert outcome(await ravi.get(REVIEW)) == (403, "forbidden")
    approve = await ravi.post(f"{REVIEW}/{organiser_id}/approve")
    reject = await ravi.post(f"{REVIEW}/{organiser_id}/reject", {"reason": "No thanks"})
    assert outcome(approve) == outcome(reject) == (403, "forbidden")


async def test_review_list_shows_oldest_first_in_pages(
    app: FastAPI, keycloak: FakeKeycloak, admin: Person
) -> None:
    for number in range(3):
        await apply(await arrive(app, keycloak, f"Person{number}"), f"Venue {number}")

    first = (await admin.get(REVIEW, page_size=2)).json()
    second = (await admin.get(REVIEW, page_size=2, page=2)).json()

    assert [item["name"] for item in first["items"]] == ["Venue 0", "Venue 1"]
    assert [item["name"] for item in second["items"]] == ["Venue 2"]
    assert (first["total"], first["page"], first["page_size"]) == (3, 1, 2)
    applicant = first["items"][0]["applicant"]
    assert applicant == {"display_name": "Person0", "email": "person0@example.com"}
    assert (await admin.get(REVIEW, status="approved")).json()["items"] == []


@pytest.mark.parametrize("query", [{"page": 0}, {"page_size": 0}, {"page_size": 51}])
async def test_review_page_limits(admin: Person, query: dict[str, int]) -> None:
    assert outcome(await admin.get(REVIEW, **query)) == (422, "invalid_input")


async def test_approval_grants_role_audits_and_signs_out(
    app: FastAPI, ravi: Person, admin: Person, keycloak: FakeKeycloak, database: Database
) -> None:
    organiser_id = await apply(ravi)

    response = await admin.post(f"{REVIEW}/{organiser_id}/approve")

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert keycloak.granted_roles == {("ravi", "organiser")}
    assert outcome(await ravi.get(ME)) == (401, "not_signed_in")
    [row] = await audit_rows(database)
    assert str(row["actor_user_id"]) == (await admin.me())["user_id"]
    assert (row["action"], str(row["subject_id"])) == ("organiser.approved", organiser_id)
    assert row["details"] == {"name": "Blue Frog"}

    ravi = await arrive(app, keycloak, "Ravi", "organiser")
    assert (await ravi.me())["organiser"]["status"] == "approved"


async def test_only_approval_lets_a_person_act_as_organiser(
    database: Database, ravi: Person, admin: Person
) -> None:
    """Later modules rely on this answer, and never on the role in Keycloak."""

    async def allowed() -> UUID | None:
        async with database.session() as session:
            service = OrganiserService(
                organisers=PostgresOrganiserRepository(session),
                roles=AsyncMock(),
                sessions=AsyncMock(),
                audit=AsyncMock(),
            )
            return await service.approved_organiser_for(user_id)

    user_id = UUID((await ravi.me())["user_id"])
    assert await allowed() is None
    organiser_id = await apply(ravi)
    assert await allowed() is None
    await admin.post(f"{REVIEW}/{organiser_id}/approve")
    assert await allowed() == UUID(organiser_id)


async def test_two_admins_approve_at_once(
    app: FastAPI, ravi: Person, admin: Person, keycloak: FakeKeycloak, database: Database
) -> None:
    other_admin = await arrive(app, keycloak, "Meera", "admin")
    path = f"{REVIEW}/{await apply(ravi)}/approve"
    keycloak.admin_seconds = 0.1

    responses = await asyncio.gather(admin.post(path), other_admin.post(path))

    assert sorted(response.status_code for response in responses) == [200, 409]
    [refused] = [response for response in responses if response.status_code == 409]
    assert outcome(refused) == (409, "already_decided")
    assert len(await audit_rows(database)) == 1


@pytest.mark.parametrize("failure", [500, 403, httpx2.ConnectError("refused")])
async def test_keycloak_failure_leaves_application_pending(
    app: FastAPI,
    ravi: Person,
    admin: Person,
    keycloak: FakeKeycloak,
    failure: int | Exception,
) -> None:
    organiser_id = await apply(ravi)
    keycloak.admin_failure = failure

    response = await admin.post(f"{REVIEW}/{organiser_id}/approve")

    assert outcome(response) == (502, "identity_unavailable")
    assert await audit_rows(app.state.database) == []
    assert (await ravi.me())["organiser"]["status"] == "pending"

    keycloak.admin_failure = None
    assert (await admin.post(f"{REVIEW}/{organiser_id}/approve")).status_code == 200


async def test_failed_audit_entry_undoes_the_approval(
    ravi: Person, admin: Person, keycloak: FakeKeycloak, monkeypatch: pytest.MonkeyPatch
) -> None:
    organiser_id = await apply(ravi)

    async def fail(*_: object, **__: object) -> None:
        raise RuntimeError("disk full")

    with monkeypatch.context() as broken:
        broken.setattr(PostgresAuditLog, "record", fail)
        response = await admin.post(f"{REVIEW}/{organiser_id}/approve")

    assert response.status_code == 500
    assert (await ravi.me())["organiser"]["status"] == "pending"
    # Keycloak already has the role. Granting it again is harmless, so trying again works.
    assert keycloak.granted_roles == {("ravi", "organiser")}
    assert (await admin.post(f"{REVIEW}/{organiser_id}/approve")).status_code == 200


async def test_rejection_is_explained_and_audited(
    app: FastAPI, ravi: Person, admin: Person, keycloak: FakeKeycloak
) -> None:
    organiser_id = await apply(ravi)

    response = await admin.post(
        f"{REVIEW}/{organiser_id}/reject", {"reason": " Please use your registered name. "}
    )

    assert response.status_code == 200
    organiser = (await ravi.me())["organiser"]
    assert organiser["status"] == "rejected"
    assert organiser["decision_reason"] == "Please use your registered name."
    [row] = await audit_rows(app.state.database)
    assert row["action"] == "organiser.rejected"
    assert row["details"]["reason"] == "Please use your registered name."
    assert keycloak.granted_roles == set()


async def test_rejection_needs_a_reason(ravi: Person, admin: Person) -> None:
    organiser_id = await apply(ravi)

    for body in ({}, {"reason": "  "}, {"reason": "x" * 501}):
        response = await admin.post(f"{REVIEW}/{organiser_id}/reject", body)
        assert outcome(response) == (422, "invalid_input")
        assert set(response.json()["error"]["fields"]) == {"reason"}


async def test_rejected_applicant_can_apply_again(
    app: FastAPI, ravi: Person, admin: Person
) -> None:
    organiser_id = await apply(ravi)
    await admin.post(f"{REVIEW}/{organiser_id}/reject", {"reason": "Wrong name"})

    assert await apply(ravi, "Blue Frog Events") == organiser_id

    organiser = (await ravi.me())["organiser"]
    assert (organiser["name"], organiser["status"]) == ("Blue Frog Events", "pending")
    assert organiser["decision_reason"] is None
    assert len(await audit_rows(app.state.database)) == 1  # The history is kept.


async def test_a_decision_is_final(ravi: Person, admin: Person) -> None:
    organiser_id = await apply(ravi)
    await admin.post(f"{REVIEW}/{organiser_id}/approve")

    reject = await admin.post(f"{REVIEW}/{organiser_id}/reject", {"reason": "Changed my mind"})

    assert outcome(reject) == (409, "already_decided")


async def test_admin_cannot_decide_own_application(admin: Person) -> None:
    organiser_id = await apply(admin)

    approve = await admin.post(f"{REVIEW}/{organiser_id}/approve")
    reject = await admin.post(f"{REVIEW}/{organiser_id}/reject", {"reason": "Testing"})

    assert outcome(approve) == outcome(reject) == (403, "own_application")


async def test_unknown_organiser_is_not_found(admin: Person) -> None:
    assert outcome(await admin.post(f"{REVIEW}/{uuid4()}/approve")) == (404, "not_found")
