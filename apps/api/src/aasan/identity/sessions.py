"""Keeps sessions and unfinished sign-ins in Redis, where they expire by themselves."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import timedelta
from uuid import UUID

import structlog
from pydantic import TypeAdapter, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from aasan.identity.domain import (
    SESSION_IDLE_LIFETIME,
    SESSION_LIFETIME,
    Session,
    SignInAttempt,
    fingerprint,
    login_unavailable,
    new_secret,
)

ATTEMPT_LIFETIME = timedelta(minutes=10)
# Longer than a renewal can take. If a copy of the API stops while holding the lock,
# the lock frees itself after this time.
LOCK_LIFETIME_SECONDS = 30
LOCK_WAIT_SECONDS = 10

_attempt = TypeAdapter(SignInAttempt)
_session = TypeAdapter(Session)

log = structlog.get_logger()


@contextmanager
def _report_outage() -> Iterator[None]:
    try:
        yield
    except RedisError as error:
        log.warning("redis_unavailable", reason=type(error).__name__)
        raise login_unavailable() from None


class RedisSignInAttemptStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def save(self, state: str, attempt: SignInAttempt) -> None:
        with _report_outage():
            await self._redis.set(
                self._key(state), _attempt.dump_json(attempt), ex=ATTEMPT_LIFETIME
            )

    async def take(self, state: str) -> SignInAttempt | None:
        with _report_outage():
            saved = await self._redis.getdel(self._key(state))
        return None if saved is None else _attempt.validate_json(saved)

    @staticmethod
    def _key(state: str) -> str:
        return f"sign-in:{fingerprint(state)}"


class RedisSessionStore:
    """Redis holds only a fingerprint of each cookie, so a leaked copy cannot be used."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def create(self, session: Session) -> str:
        token = new_secret()
        mark, sessions_of_user = fingerprint(token), _user_key(session.user_id)
        with _report_outage():
            async with self._redis.pipeline(transaction=True) as changes:
                changes.set(_key(mark), _session.dump_json(session), ex=SESSION_IDLE_LIFETIME)
                # A list of the user's sessions, for signing out everywhere.
                changes.sadd(sessions_of_user, mark)
                changes.expire(sessions_of_user, SESSION_LIFETIME + SESSION_IDLE_LIFETIME)
                await changes.execute()
        return token

    async def get(self, token: str) -> Session | None:
        with _report_outage():
            saved = await self._redis.getex(_key(fingerprint(token)), ex=SESSION_IDLE_LIFETIME)
        return _read(saved)

    async def update(self, token: str, session: Session) -> bool:
        with _report_outage():
            saved = await self._redis.set(
                _key(fingerprint(token)),
                _session.dump_json(session),
                ex=SESSION_IDLE_LIFETIME,
                xx=True,  # Only if it still exists.
            )
        return bool(saved)

    async def delete(self, token: str) -> None:
        mark = fingerprint(token)
        with _report_outage():
            session = _read(await self._redis.getdel(_key(mark)))
            if session is not None:
                await self._redis.srem(_user_key(session.user_id), mark)

    async def delete_all_for_user(self, user_id: UUID) -> list[Session]:
        with _report_outage():
            found = await self._redis.smembers(_user_key(user_id))
            marks = [mark.decode() if isinstance(mark, bytes) else mark for mark in found]
            if not marks:
                return []
            async with self._redis.pipeline(transaction=True) as changes:
                for mark in marks:
                    changes.getdel(_key(mark))
                # Remove only what was read, so a session created just now stays listed.
                changes.srem(_user_key(user_id), *marks)
                *deleted, _ = await changes.execute()
        return [session for session in map(_read, deleted) if session is not None]

    @asynccontextmanager
    async def lock(self, token: str) -> AsyncIterator[None]:
        lock = self._redis.lock(
            f"renewing:{fingerprint(token)}",
            timeout=LOCK_LIFETIME_SECONDS,
            blocking_timeout=LOCK_WAIT_SECONDS,
            sleep=0.05,
            raise_on_release_error=False,
        )
        with _report_outage():
            acquired = await lock.acquire()
        if not acquired:
            raise login_unavailable()
        try:
            yield
        finally:
            with _report_outage():
                await lock.release()


def _key(mark: str) -> str:
    return f"session:{mark}"


def _user_key(user_id: UUID) -> str:
    return f"user-sessions:{user_id}"


def _read(saved: bytes | str | None) -> Session | None:
    if saved is None:
        return None
    try:
        return _session.validate_json(saved)
    except ValidationError:
        # Saved by an older release in another shape. Signing in again fixes it.
        log.warning("session_unreadable")
        return None
