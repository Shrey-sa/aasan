"""Rules about users and signing in. No framework imports."""

import hashlib
import secrets
from base64 import urlsafe_b64encode
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from aasan.shared.errors import AppError

LONGEST_RETURN_PATH = 2048
# A session ends after this long without use...
SESSION_IDLE_LIFETIME = timedelta(minutes=30)
# ...and after this long however much it is used.
SESSION_LIFETIME = timedelta(hours=8)


class Role(StrEnum):
    CUSTOMER = "customer"
    ORGANISER = "organiser"
    ADMIN = "admin"


@dataclass(frozen=True)
class TokenSet:
    """What Keycloak told us about a person, and how to ask again later."""

    subject: str
    email: str
    display_name: str
    roles: frozenset[Role]
    access_expires_at: datetime
    refresh_token: str = field(repr=False)


@dataclass(frozen=True)
class Session:
    user_id: UUID
    csrf_token: str = field(repr=False)
    created_at: datetime
    tokens: TokenSet


@dataclass(frozen=True)
class SignInAttempt:
    """What we remember while someone is away on Keycloak's sign-in page."""

    nonce: str = field(repr=False)
    code_verifier: str = field(repr=False)
    return_to: str
    browser_key_hash: str


class OrganiserStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class Applicant:
    user_id: UUID
    subject: str
    email: str
    display_name: str


@dataclass(frozen=True)
class Organiser:
    id: UUID
    name: str
    status: OrganiserStatus
    created_at: datetime
    decision_reason: str | None
    applicant: Applicant


class SignInEnded(Exception):  # noqa: N818 - an answer from Keycloak, not a fault
    """Keycloak will not renew this sign-in: it expired, or the account was disabled."""


def not_signed_in() -> AppError:
    return AppError("not_signed_in", 401, "Please sign in.")


def csrf_failed() -> AppError:
    return AppError("csrf_failed", 403, "This request could not be verified. Reload the page.")


def forbidden() -> AppError:
    return AppError("forbidden", 403, "You do not have access to this.")


def already_applied() -> AppError:
    return AppError("already_applied", 409, "You have already applied to be an organiser.")


def already_decided() -> AppError:
    return AppError("already_decided", 409, "Someone has already decided on this application.")


def own_application() -> AppError:
    return AppError("own_application", 403, "Another admin must decide on your application.")


def organiser_not_found() -> AppError:
    return AppError("not_found", 404, "This organiser does not exist.")


def identity_unavailable() -> AppError:
    return AppError(
        "identity_unavailable", 502, "The sign-in system did not respond. Nothing was changed."
    )


def login_failed() -> AppError:
    """One answer for every cause, so that an attacker learns nothing."""
    return AppError("login_failed", 400, "Sign-in did not finish. Please try again.")


def login_unavailable() -> AppError:
    return AppError("login_unavailable", 503, "Sign-in is not available. Please try again soon.")


def new_secret() -> str:
    """A value nobody can guess: 256 random bits, safe to use in a web address."""
    return secrets.token_urlsafe(32)


def fingerprint(secret: str) -> str:
    """Lets us recognise a secret later without storing the secret itself."""
    return hashlib.sha256(secret.encode()).hexdigest()


def code_challenge(verifier: str) -> str:
    """The PKCE challenge: proof of the verifier that does not reveal it (RFC 7636)."""
    return urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()


def safe_return_path(wanted: str) -> str:
    """Allow only a path on our own site, so that sign-in cannot send people elsewhere.

    Browsers read "//host" and "/\\host" as another site, and ignore tabs and line breaks.
    """
    on_our_site = (
        wanted.startswith("/")
        and not wanted.startswith("//")
        and "\\" not in wanted
        and wanted.isprintable()
        and len(wanted) <= LONGEST_RETURN_PATH
    )
    return wanted if on_our_site else "/"
