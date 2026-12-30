# 3. Approving an organiser

**Status:** accepted, stage 1

## Situation

An approval changes two systems: our database says "approved", and Keycloak gives the role that makes a one-time code necessary. No transaction can cover both, so one can succeed while the other fails.

## Decision

Everything happens while our own transaction is still open, in this order:

1. Lock the application in our database, so that two admins cannot decide together.
2. Give the role in Keycloak.
3. Save our decision and its audit entry.
4. Sign the person out, so that their next sign-in asks for a code.

Our record decides who may act as an organiser. The role alone gives nobody a right to any event.

## Other options

| Option | Why not |
| --- | --- |
| Save our decision first, then tell Keycloak | If Keycloak then fails, somebody can publish events without ever being asked for a code |
| Save a message and tell Keycloak later (outbox) | Survives more kinds of failure, but needs a worker that does not exist yet. Stage 6 adds one |
| Let Keycloak alone decide | A mistake in Keycloak would be enough to publish events, and our audit log would not know who approved |

## What follows

- If step 3 or 4 fails, the application stays "pending" and the admin can approve again. Giving a role twice does no harm.
- Until then the person has a role that gives no rights, and is asked for a code once too often. That is the harmless direction to fail in.
- When Keycloak is down, nobody can be approved.
- Nobody can decide on their own application, so a new installation needs two people.
