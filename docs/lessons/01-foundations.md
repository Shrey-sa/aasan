# Lesson 1: Foundations

Stage 1 lets people sign in, lets organisers publish events, and lets everybody find them. No tickets are sold yet. The work went into three questions that are expensive to answer later:

1. How do we know who is asking, and what they may do?
2. How do we keep the code easy to change?
3. How do we notice when something breaks?

## Follow one click

An organiser presses **Publish event**. This is what happens:

| Step | Where | What it does |
| --- | --- | --- |
| 1 | `ConfirmAction.tsx` | Asks for confirmation, then sends one request, even after a double click |
| 2 | `lib/api.ts` | Adds the CSRF token |
| 3 | `proxy.ts` | Forwards `/api` to the API, so the browser knows only one address |
| 4 | `shared/web.py` | Gives the request an ID, which every log line repeats |
| 5 | `identity/dependencies.py` | Finds the session in Redis and compares the CSRF token |
| 6 | `shared/db.py` | Opens one transaction for the whole request |
| 7 | `catalogue/service.py` | Finds the organiser, locks the event and checks the rules |
| 8 | `catalogue/repository.py` | Saves it. Every query names the organiser |
| 9 | `shared/db.py` | Saves the transaction, and only then sends the answer |

Try it with the browser's developer tools open, under **Network**. Copy the `X-Request-ID` of the answer, and find it in `make logs`.

## Three ideas to keep

**Checking who somebody is differs from checking what they may do.** Signing in answers the first question. An organiser who is signed in correctly must still not open another organiser's event. So the check is part of the database query itself: an event that is not yours is not found. The answer is 404 and not 403, because 403 would tell them that the event exists.

**Business rules do not know about the web.** `catalogue/service.py` never imports FastAPI, a database library or Redis. It asks for a "clock" and a "repository", and `main.py` hands them over. That is why a test can move the clock to next year, and why stage 4 can replace PostgreSQL holds with Redis without touching the rules.

**Order decides what a failure leaves behind.** No transaction covers both Keycloak and our database. So we choose the order in which a failure does the least harm. [Decision 3](../decisions/0003-organiser-approval.md) works through it.

## What stands where

| Part | Job | If it stops |
| --- | --- | --- |
| Next.js | Draws pages on the server | No pages |
| FastAPI | Rules, access and data | Pages show an error with a request ID |
| PostgreSQL | Users, organisers, venues, events and the audit log | Nothing can be read or changed |
| Redis | Sessions and unfinished sign-ins | Everybody can browse the public pages, but nobody can sign in or use their session |
| Keycloak | Passwords and one-time codes | Nobody can sign in. People who are signed in get a temporary error once their access token expires, after at most 5 minutes |

There is one copy of each, so each is a single point of failure. Stage 5 starts to change that.

## Break it

Run `make seed` first. It adds an account for each kind of person and shows the codes.

1. **Open another organiser's event.** Sign in as `organiser@aasan.example`. Open any event from the front page, and copy the ID from its address. Then open `/organiser/events/` followed by that ID. You should get "This page does not exist".

2. **Stop Keycloak while you are signed in.** Your account page should keep working for up to 5 minutes. Then it shows an error, but you are not signed out: it works again once Keycloak is back.

   ```bash
   docker compose -p aasan stop keycloak
   docker compose -p aasan start keycloak   # afterwards
   ```

3. **Remove the ownership check.** In `catalogue/repository.py`, find the last function that names `organiser_id` and delete that condition. Run `make test`. `test_other_organisers_event_is_not_found` should fail. Put it back with `git restore apps/api`.

4. **Send a change without the CSRF token.** While signed in, paste this into the browser's console. It should print 403:

   ```js
   (await fetch("/api/v1/auth/logout", { method: "POST" })).status;
   ```

## How it is tested

| Kind of test | Finds | Command |
| --- | --- | --- |
| Types, style and import rules | Mistakes that need no running code | `make check` |
| API tests with a real PostgreSQL and Redis | Wrong rules, missing checks, two people at the same moment | `make test` |
| Generated requests, from the API's own description | Input that nobody thought of | `make test` |
| Components in a real browser | Broken forms and dialogs, accessibility problems | `make check` |
| The whole site in a real browser | Parts that work alone but not together | `make e2e` |
| Scans | Leaked secrets, risky code, vulnerable packages | `make scan` |

There are many small tests and few large ones on purpose. The large ones are slow and say only that something is wrong. The small ones say what.

A passing test proves little until you have seen it fail. In this stage, protections were removed one at a time to see whether a test noticed. Several times none did, and the test was made stronger.

## What is still missing

| Known limit | Solved in |
| --- | --- |
| A request repeated by the network can create two drafts | Stage 2, idempotency keys |
| The public list has no index of its own, and page numbers can shift | Stage 3 |
| Every page asks the database | Stage 4, caching |
| One copy of the API, and no TLS | Stage 5 |
| Approval stops when Keycloak is down | Stage 6, outbox |
| The API's database user owns its tables. The API's Keycloak account could give anybody the admin role | Stage 11 |

## The decisions

1. [One application with separate modules](../decisions/0001-modular-application.md)
2. [Sessions stay on the server](../decisions/0002-server-side-sessions.md)
3. [Approving an organiser](../decisions/0003-organiser-approval.md)
