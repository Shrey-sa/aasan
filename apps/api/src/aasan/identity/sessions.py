"""Keeps sessions and unfinished sign-ins in Redis, where they expire by themselves."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta

import structlog
from pydantic import TypeAdapter
from redis.asyncio import Redis
from redis.exceptions import RedisError

from aasan.identity.domain import (
    Session,
    SignInAttempt,
    fingerprint,
    login_unavailable,
    new_secret,
)

ATTEMPT_LIFETIME = timedelta(minutes=10)
SESSION_IDLE_LIFETIME = timedelta(minutes=30)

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
        with _report_outage():
            await self._redis.set(
                f"session:{fingerprint(token)}",
                _session.dump_json(session),
                ex=SESSION_IDLE_LIFETIME,
            )
        return token
