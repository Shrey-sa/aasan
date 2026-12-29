"""Use cases for becoming an organiser. No framework imports."""

from uuid import UUID

from aasan.identity.domain import (
    Organiser,
    OrganiserStatus,
    Role,
    already_applied,
    already_decided,
    organiser_not_found,
    own_application,
)
from aasan.identity.ports import OrganiserRepository, RoleGranter, SignsPeopleOut
from aasan.shared.audit import AuditLog
from aasan.shared.paging import Page


class OrganiserService:
    def __init__(
        self,
        *,
        organisers: OrganiserRepository,
        roles: RoleGranter,
        sessions: SignsPeopleOut,
        audit: AuditLog,
    ) -> None:
        self._organisers = organisers
        self._roles = roles
        self._sessions = sessions
        self._audit = audit

    async def for_user(self, user_id: UUID) -> Organiser | None:
        return await self._organisers.for_user(user_id)

    async def approved_organiser_for(self, user_id: UUID) -> UUID | None:
        """The organiser this person may act for. Only our own record counts, not a role."""
        organiser = await self._organisers.for_user(user_id)
        if organiser is None or organiser.status is not OrganiserStatus.APPROVED:
            return None
        return organiser.id

    async def apply(self, user_id: UUID, name: str) -> Organiser:
        existing = await self._organisers.for_user(user_id)
        if existing is None:
            added = await self._organisers.add(user_id=user_id, name=name)
            if added is None:  # The same person applied twice at the same moment.
                raise already_applied()
            return added

        locked = await self._lock(existing.id)
        if locked.status is not OrganiserStatus.REJECTED:
            raise already_applied()
        return await self._organisers.reopen(locked.id, name=name)

    async def list_for_review(
        self, status: OrganiserStatus, *, page: int, page_size: int
    ) -> Page[Organiser]:
        items, total = await self._organisers.page(status, page=page, page_size=page_size)
        return Page(items=items, page=page, page_size=page_size, total=total)

    async def approve(self, admin_id: UUID, organiser_id: UUID) -> Organiser:
        organiser = await self._lock_for_decision(admin_id, organiser_id)
        # No transaction covers both Keycloak and our database, so the order matters.
        # Keycloak changes while ours can still be undone. If anything fails after this,
        # our record stays "pending", the spare role gives no rights, and approving again
        # works. Saving ours first could leave an organiser who is never asked for a code.
        await self._roles.grant_role(organiser.applicant.subject, Role.ORGANISER)
        decided = await self._decide(admin_id, organiser, OrganiserStatus.APPROVED)
        # The next sign-in brings the new role, and asks for the one-time code.
        await self._sessions.sign_out_everywhere(organiser.applicant.user_id)
        return decided

    async def reject(self, admin_id: UUID, organiser_id: UUID, reason: str) -> Organiser:
        organiser = await self._lock_for_decision(admin_id, organiser_id)
        return await self._decide(admin_id, organiser, OrganiserStatus.REJECTED, reason)

    async def _lock_for_decision(self, admin_id: UUID, organiser_id: UUID) -> Organiser:
        organiser = await self._lock(organiser_id)
        if organiser.applicant.user_id == admin_id:
            raise own_application()
        if organiser.status is not OrganiserStatus.PENDING:
            raise already_decided()
        return organiser

    async def _lock(self, organiser_id: UUID) -> Organiser:
        organiser = await self._organisers.lock(organiser_id)
        if organiser is None:
            raise organiser_not_found()
        return organiser

    async def _decide(
        self,
        admin_id: UUID,
        organiser: Organiser,
        status: OrganiserStatus,
        reason: str | None = None,
    ) -> Organiser:
        decided = await self._organisers.decide(
            organiser.id, status=status, by=admin_id, reason=reason
        )
        details = {"name": organiser.name}
        if reason is not None:
            details["reason"] = reason
        await self._audit.record(
            actor_id=admin_id,
            action=f"organiser.{status}",
            subject_type="organiser",
            subject_id=organiser.id,
            details=details,
        )
        return decided
