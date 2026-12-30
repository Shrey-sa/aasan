# 2. Sessions stay on the server

**Status:** accepted, stage 1

## Situation

Keycloak gives Aasan tokens after a person signs in. Whoever holds them can act as that person. Something must remember in the browser that somebody is signed in.

## Decision

The API keeps the tokens in Redis. The browser receives only a random session number, in an HTTP-only cookie that no script can read.

- Redis stores a fingerprint of the number, not the number itself. A leaked copy of Redis cannot be used to sign in.
- A session ends after 30 minutes without use, and after 8 hours in any case.
- Every request that changes something must also carry a CSRF token, because browsers send cookies by themselves.

## Other options

| Option | Why not |
| --- | --- |
| Tokens in the browser's local storage | One harmful script on the page could copy them and use them elsewhere |
| A signed token (JWT) in a cookie, and nothing on the server | It stays valid until it expires, so "sign out of every browser" cannot work without keeping a list on the server after all |

## What follows

- Signing somebody out works at once, which approving an organiser relies on.
- Every request asks Redis. When Redis is down, nobody can use their session, and it answers with a temporary error.
- Several copies of the API can share the sessions, which stage 5 needs.
- When an access token expires, two tabs may try to renew it together. A lock in Redis lets only one of them do it.
