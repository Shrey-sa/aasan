"""Web addresses for applying to be an organiser, and for deciding on applications."""

from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from aasan.identity.dependencies import Access, CurrentUser
from aasan.identity.domain import Organiser, OrganiserStatus, Role
from aasan.identity.organisers import OrganiserService
from aasan.identity.routes import MyOrganiser
from aasan.shared.db import DbSession
from aasan.shared.paging import Page
from aasan.shared.text import PlainLine
from aasan.shared.web import DEFAULT_PAGE_SIZE, PageNumber, PageSize, errors


class Application(BaseModel):
    name: PlainLine = Field(min_length=3, max_length=100)


class Rejection(BaseModel):
    reason: PlainLine = Field(min_length=3, max_length=500)


class ApplicantDetails(BaseModel):
    display_name: str
    email: str


class OrganiserForReview(BaseModel):
    id: UUID
    name: str
    status: OrganiserStatus
    created_at: datetime
    decision_reason: str | None
    applicant: ApplicantDetails

    @classmethod
    def of(cls, organiser: Organiser) -> Self:
        return cls(
            id=organiser.id,
            name=organiser.name,
            status=organiser.status,
            created_at=organiser.created_at,
            decision_reason=organiser.decision_reason,
            applicant=ApplicantDetails(
                display_name=organiser.applicant.display_name, email=organiser.applicant.email
            ),
        )


def create_organiser_router(
    *, organisers_for: Callable[[AsyncSession], OrganiserService], access: Access
) -> APIRouter:
    # Every route here needs a signed-in person, and asks Keycloak about them now and then.
    router = APIRouter(tags=["organisers"], responses=errors(401, 403, 503))
    SignedIn = Annotated[CurrentUser, Depends(access.current_user)]  # noqa: N806
    Admin = Annotated[CurrentUser, Depends(access.require_role(Role.ADMIN))]  # noqa: N806

    @router.post("/organisers", status_code=201, responses=errors(400, 409, 422))
    async def apply(db: DbSession, user: SignedIn, application: Application) -> MyOrganiser:
        """Apply to be an organiser, or apply again after a rejection."""
        return MyOrganiser.of(await organisers_for(db).apply(user.user_id, application.name))

    @router.get("/admin/organisers", responses=errors(422))
    async def review_list(
        db: DbSession,
        _: Admin,
        status: OrganiserStatus = OrganiserStatus.PENDING,
        page: PageNumber = 1,
        page_size: PageSize = DEFAULT_PAGE_SIZE,
    ) -> Page[OrganiserForReview]:
        """List applications, oldest first."""
        found = await organisers_for(db).list_for_review(status, page=page, page_size=page_size)
        return Page(
            items=[OrganiserForReview.of(organiser) for organiser in found.items],
            page=found.page,
            page_size=found.page_size,
            total=found.total,
        )

    @router.post("/admin/organisers/{organiser_id}/approve", responses=errors(404, 409, 422, 502))
    async def approve(db: DbSession, admin: Admin, organiser_id: UUID) -> OrganiserForReview:
        """Approve an application. The person is signed out and signs in again with a code."""
        return OrganiserForReview.of(await organisers_for(db).approve(admin.user_id, organiser_id))

    @router.post("/admin/organisers/{organiser_id}/reject", responses=errors(400, 404, 409, 422))
    async def reject(
        db: DbSession, admin: Admin, organiser_id: UUID, rejection: Rejection
    ) -> OrganiserForReview:
        """Reject an application and tell the person why."""
        return OrganiserForReview.of(
            await organisers_for(db).reject(admin.user_id, organiser_id, rejection.reason)
        )

    return router
