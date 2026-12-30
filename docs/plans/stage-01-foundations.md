# Aasan stage 1 plan: Foundations

Dec 29, 2026 · Dushyant Chauhan

## Goal

At the end of stage 1, one command starts Aasan. A customer can sign in and browse events, an approved organiser can publish them, and an admin can approve organisers.

This plan follows the approved [design document](../design.md).

| Included | Left for later |
| --- | --- |
| Sign-in, sign-out, MFA for organisers and admins | Seats, holds, payment and tickets (stage 2) |
| Organiser applications, approval and audit log | Event images, infinite scroll and speed tuning (stage 3) |
| Venues, events, publishing and public listing | Redis for caching (stage 4); here it stores sessions only |
| Design system and all stage 1 screens | Nginx (stage 5); Next.js forwards API calls until then |
| Tests, security scans and automated checks | Monitoring (stage 3) |

## Set up before we start

- [ ] Confirm that WSL2 and Docker are allowed on the laptop
- [ ] Install Ubuntu in WSL2 and set its memory limit to 10 GB
- [ ] Install Docker Engine, Git and Make inside Ubuntu
- [ ] Create an empty public GitHub repository named `aasan`
- [ ] Check that Git uses a private "noreply" email address

Python, Node.js and the databases run inside containers, so they do not need installing.

## How each task works

Every task is one branch and one pull request, built in the same five steps.

1. Write the tests listed in the task.
2. Run them and confirm they fail for the expected reason.
3. Write the simplest code that passes.
4. Run `make check`, which covers formatting, types, module boundaries and tests.
5. Open the pull request with a short explanation. The owner runs it, asks questions and merges.

Claude tests against a local PostgreSQL and Redis. GitHub’s automated checks and the owner’s laptop also run the full container setup.

## Fixed decisions

**Versions.** Exact versions are locked in the repository.

| Part | Version |
| --- | --- |
| Python, FastAPI, SQLAlchemy, Alembic | 3.13, 0.170, 2.1, 1.20 |
| PostgreSQL, Redis, Keycloak | 18, 8, 26.8 |
| Node.js, Next.js, React | 24, 16.5, 19.3 |
| TypeScript | 5.9; the API client generator does not support newer versions yet |
| Tailwind CSS, Zod, TanStack Query | 4.3, 4.6, 5 |

**Module layout**

```text
apps/api/src/aasan/
  main.py        builds the app and connects real implementations
  shared/        settings, database, errors, logging, clock, paging, audit
  identity/      users, sign-in, sessions, organisers
  catalogue/     venues and events
    domain.py      rules, with no framework imports
    ports.py       interfaces the service needs
    service.py     use cases
    repository.py  PostgreSQL implementation
    routes.py      HTTP only
apps/web/
  src/app/         pages, grouped into public, account, organiser, admin
  src/components/  design system
  src/features/    event, organiser and admin features
  src/lib/         API client and session helpers
```

`identity` follows the same five-file layout as `catalogue`. Neither module imports the other.

**Data**

| Table | Columns |
| --- | --- |
| `users` | id, keycloak\_subject (unique), email, display\_name, created\_at |
| `organisers` | id, name, status (pending, approved, rejected), created\_at, decided\_by, decided\_at, decision\_reason |
| `organiser_members` | organiser\_id, user\_id (unique, so one organiser per user) |
| `venues` | id, organiser\_id, name, city, timezone |
| `events` | id, organiser\_id, venue\_id, title, description, category, starts\_at, sales\_open\_at, status (draft, published, cancelled), created\_at |
| `audit_logs` | id, actor\_user\_id, action, subject\_type, subject\_id, details, created\_at |

**API, all under `/api/v1`**

| Route | Who |
| --- | --- |
| `GET /auth/login`, `GET /auth/callback` | Anyone |
| `POST /auth/logout`, `POST /auth/logout-all`, `GET /me` | Signed in |
| `GET /events`, `GET /events/{id}` | Anyone |
| `POST /organisers` | Signed in |
| `GET, POST /organiser/venues` | Approved organiser |
| `GET, POST /organiser/events` | Approved organiser |
| `GET, PATCH /organiser/events/{id}` | Owner of the event |
| `POST /organiser/events/{id}/publish`, `.../cancel` | Owner of the event |
| `GET /admin/organisers` | Admin |
| `POST /admin/organisers/{id}/approve`, `.../reject` | Admin |

**Fixed values**

- Sessions end after 30 minutes without use, and always after 8 hours. A sign-in attempt lasts 10 minutes.
- Lists show 12 items by default and 50 at most.
- Titles have 3 to 120 characters; descriptions have up to 5,000.
- Categories are music, comedy, theatre, sports and workshop.
- Another organiser’s event returns “not found”, so its existence is not revealed.
- Every error has the form `{"error": {"code", "message", "request_id", "fields"}}`; `fields` appears only for invalid input.

## Task 1: Project base and automated checks

**You learn:** how a team keeps `main` working from the first commit.

**Files:** `Makefile`, `infra/compose/compose.yaml`, `.env.example`, `.gitattributes`, `.githooks/pre-commit`, `.github/workflows/check.yml`, `apps/api/pyproject.toml`, `apps/api/src/aasan/main.py`, `apps/api/src/aasan/shared/config.py`, `apps/api/Dockerfile`

**Provides**

```python
def create_app(settings: Settings) -> FastAPI: ...
# GET /healthz -> 200 {"status": "ok"}
# make up | make down | make check | make test
```

| Test | Expected result |
| --- | --- |
| `test_healthz_returns_ok` | 200 and `{"status": "ok"}` |
| `test_settings_require_database_url` | Startup fails with a message naming the missing setting |
| Import rules | `domain.py` and `service.py` cannot import FastAPI, SQLAlchemy or Redis; `identity` and `catalogue` cannot import each other |
| Secret check | A commit containing a sample key is blocked |

**Checks on GitHub:** Ruff, mypy in strict mode, import rules, pytest, Gitleaks, Semgrep and Trivy. After the first successful run, `main` is protected.

**Commit:** `chore: add project base and automated checks`

## Task 2: Database, errors and request tracing

**You learn:** migrations, one transaction per request, and following a request through the logs.

**Files:** `shared/db.py`, `shared/errors.py`, `shared/logs.py`, `shared/web.py`, `shared/clock.py`, `shared/paging.py`, `shared/audit.py`, `shared/audit_repository.py`, `apps/api/migrations/versions/0001_audit_logs.py`

**Provides**

```python
DbSession  # ask for this type in a route: saved on success, undone on error, always before the response

class AppError(Exception):
    code: str
    status: int
    message: str
    fields: dict[str, str] | None

class Clock(Protocol):
    def now(self) -> datetime: ...  # always UTC

class AuditLog(Protocol):
    async def record(self, *, actor_id: UUID, action: str, subject_type: str,
                     subject_id: UUID, details: dict[str, str]) -> None: ...

class Page[T](BaseModel):
    items: list[T]
    page: int
    page_size: int
    total: int
```

| Test | Expected result |
| --- | --- |
| `test_known_error_uses_standard_shape` | Code, message and request ID are present |
| `test_unexpected_error_hides_details` | 500 with code `internal_error`; the stack trace appears only in logs |
| `test_request_id_is_returned_and_logged` | The response header and log line match |
| `test_unsafe_request_id_is_replaced` | An ID with line breaks or over 64 characters is discarded |
| `test_migrations_up_down_up` | Every migration can be applied, reversed and applied again |
| `test_audit_rows_cannot_change` | A database trigger refuses updates and deletes |
| `test_readyz_reports_database_down` | `GET /readyz` returns 503 |

**Commit:** `feat: add database, errors and request tracing`

## Task 3: Sign-in with Keycloak

**You learn:** the OpenID Connect code flow, PKCE, and why the browser never sees a token.

**Files:** `infra/keycloak/aasan-realm.json`, `identity/domain.py`, `identity/ports.py`, `identity/service.py`, `identity/oidc.py`, `identity/sessions.py`, `identity/repository.py`, `identity/routes.py`, `migrations/versions/0002_users.py`

**Provides**

```python
class Role(StrEnum):
    CUSTOMER = "customer"
    ORGANISER = "organiser"
    ADMIN = "admin"

@dataclass(frozen=True)
class TokenSet:
    subject: str
    email: str
    display_name: str
    roles: frozenset[Role]
    access_expires_at: datetime
    refresh_token: str

@dataclass(frozen=True)
class Session:
    user_id: UUID
    csrf_token: str
    created_at: datetime
    tokens: TokenSet

class IdentityProvider(Protocol):
    def authorization_url(self, *, state: str, nonce: str, code_challenge: str) -> str: ...
    async def exchange_code(self, *, code: str, code_verifier: str, nonce: str) -> TokenSet: ...
    async def refresh(self, refresh_token: str) -> TokenSet: ...      # added in task 4
    async def end_session(self, refresh_token: str) -> None: ...      # added in task 4
    async def grant_role(self, subject: str, role: Role) -> None: ... # added in task 5

class SessionStore(Protocol):
    async def create(self, session: Session) -> str: ...  # returns the cookie value
    # The rest are added in task 4.
    async def get(self, token: str) -> Session | None: ...
    async def update(self, token: str, session: Session) -> bool: ...  # False if already deleted
    async def delete(self, token: str) -> None: ...
    async def delete_all_for_user(self, user_id: UUID) -> list[Session]: ...
    def lock(self, token: str) -> AbstractAsyncContextManager[None]: ...
```

**Decisions**

- The session cookie is `aasan_session`: HTTP-only, Secure, SameSite=Lax. Redis stores only a SHA-256 hash of its value.
- Keycloak is reached at `localhost:8080` by the browser and `keycloak:8080` by the API, with one public issuer address.
- Keycloak requires a one-time code for anyone with the organiser or admin role.

| Test | Expected result |
| --- | --- |
| `test_login_redirect_has_state_nonce_and_pkce` | All three are present; PKCE method is S256 |
| `test_callback_creates_user_and_secure_cookie` | One user row; all three cookie flags are set |
| `test_second_login_reuses_user` | Still one row; name and email are refreshed |
| `test_callback_rejects_wrong_or_reused_state` | 400 with code `login_failed` |
| `test_callback_rejects_another_browser` | A valid state from a different browser is refused |
| `test_return_to_stays_on_site` | `https://evil.example`, `//evil.example` and `/\evil.example` all become `/` |
| `test_redis_never_holds_raw_cookie_value` | Only the hash is found |

**Commit:** `feat: add sign-in with Keycloak`

## Task 4: Session safety and roles

**You learn:** CSRF, session expiry, refresh token rotation and a real race condition.

**Files:** `identity/dependencies.py`, `identity/service.py`, `identity/sessions.py`, `identity/routes.py`

**Uses:** `SessionStore`, `IdentityProvider`, `Clock`

**Provides**

```python
@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    roles: frozenset[Role]

async def current_user(request: Request) -> CurrentUser: ...
def require_role(role: Role) -> Callable[..., Awaitable[CurrentUser]]: ...
# GET /me -> user_id, email, display_name, roles, csrf_token, organiser (added in task 5)
```

POST, PATCH and DELETE requests from signed-in users must send the CSRF token in `X-CSRF-Token`. A short Redis lock allows only one token refresh per session at a time.

| Test | Expected result |
| --- | --- |
| `test_no_session_is_rejected` | 401 with code `not_signed_in` |
| `test_missing_or_wrong_csrf_is_rejected` | 403 with code `csrf_failed`; nothing changes |
| `test_idle_session_ends_after_30_minutes` | Valid at 29 minutes, ended at 31 |
| `test_active_session_ends_after_8_hours` | Ended even with constant use |
| `test_two_tabs_refresh_once` | Two simultaneous requests both succeed; Keycloak is called once |
| `test_refused_refresh_ends_session` | 401 and the session is deleted |
| `test_keycloak_outage_keeps_session` | 503 with code `login_unavailable`; the session still exists |
| `test_logout_all_ends_every_session` | Both browsers are signed out |
| `test_customer_cannot_open_admin_routes` | 403 with code `forbidden` |

**Commit:** `feat: protect sessions and enforce roles`

## Task 5: Organiser applications and approval

**You learn:** row locking, audit trails, and changing two systems that cannot share a transaction.

**Files:** `identity/organisers.py` (use cases), `identity/organiser_routes.py`, `identity/keycloak_admin.py`, `identity/keycloak_http.py`, `identity/repository.py`, `shared/text.py`, `migrations/versions/0003_organisers.py`

**Uses:** `IdentityProvider.grant_role`, `SessionStore.delete_all_for_user`, `AuditLog`

**Provides**

```python
class OrganiserService:
    async def apply(self, user_id: UUID, name: str) -> Organiser: ...
    async def list_for_review(self, status: OrganiserStatus, page: int,
                              page_size: int) -> Page[Organiser]: ...
    async def approve(self, admin_id: UUID, organiser_id: UUID) -> Organiser: ...
    async def reject(self, admin_id: UUID, organiser_id: UUID, reason: str) -> Organiser: ...
    async def approved_organiser_for(self, user_id: UUID) -> UUID | None: ...
```

Approval locks the organiser row, grants the Keycloak role, then saves the status and audit entry. If Keycloak fails, nothing is saved. Granting a role twice is harmless, so a retry is safe. The user is then signed out, so the next sign-in asks for MFA.

| Test | Expected result |
| --- | --- |
| `test_application_starts_pending` | Status is `pending` |
| `test_second_application_is_rejected` | 409 with code `already_applied` |
| `test_rejected_applicant_can_apply_again` | The same organiser returns to `pending` |
| `test_approval_grants_role_audits_and_signs_out` | Role granted, one audit row, no sessions left |
| `test_two_admins_approve_at_once` | One succeeds, one gets 409 `already_decided`; one audit row |
| `test_keycloak_failure_leaves_application_pending` | 502 with code `identity_unavailable`; no audit row |
| `test_admin_cannot_approve_own_application` | 403 with code `own_application` |
| `test_rejection_needs_a_reason` | 422 naming the `reason` field |

**Commit:** `feat: add organiser applications and approval`

## Task 6: Venues and events

**You learn:** ownership checks, time zones, and rules kept apart from the web framework.

**Files:** `catalogue/domain.py`, `catalogue/ports.py`, `catalogue/service.py`, `catalogue/repository.py`, `catalogue/routes.py`, `migrations/versions/0004_venues_events.py`, `main.py`

**Uses:** `approved_organiser_for`, connected in `main.py` through this interface:

```python
class OrganiserDirectory(Protocol):
    async def approved_organiser_for(self, user_id: UUID) -> UUID | None: ...
```

**Provides**

```python
def to_utc(local: datetime, timezone: str) -> datetime: ...

class EventDraft(BaseModel):
    venue_id: UUID
    title: str
    description: str
    category: Category
    starts_at_local: datetime
    sales_open_at_local: datetime

class EventChanges(BaseModel):  # same fields as EventDraft, all optional
    ...

class CatalogueService:
    async def add_venue(self, user_id: UUID, name: str, city: str, timezone: str) -> Venue: ...
    async def list_venues(self, user_id: UUID) -> list[Venue]: ...
    async def create_event(self, user_id: UUID, draft: EventDraft) -> Event: ...
    async def update_event(self, user_id: UUID, event_id: UUID, changes: EventChanges) -> Event: ...
    async def publish_event(self, user_id: UUID, event_id: UUID) -> Event: ...
    async def cancel_event(self, user_id: UUID, event_id: UUID) -> Event: ...
    async def list_own_events(self, user_id: UUID, page: int, page_size: int) -> Page[Event]: ...
    async def get_own_event(self, user_id: UUID, event_id: UUID) -> Event: ...
```

**Rules:** sales open before the event starts, and a published event must start in the future. After publishing, only the title and description can change. Cancelling cannot be undone.

| Test | Expected result |
| --- | --- |
| `test_unapproved_user_cannot_create_event` | 403 with code `organiser_not_approved` |
| `test_other_organisers_event_is_not_found` | 404 for read, update, publish and cancel |
| `test_other_organisers_venue_cannot_be_used` | 422 naming `venue_id` |
| `test_time_is_stored_in_utc` | 19:30 on 14 February 2027 in `Asia/Kolkata` becomes 14:00 UTC |
| `test_impossible_local_time_is_rejected` | A time skipped by a clock change gives 422 |
| `test_unknown_timezone_is_rejected` | 422 naming `timezone` |
| `test_valid_events_always_open_sales_first` | Holds for generated dates and time zones |
| `test_cannot_publish_past_event` | 409 with code `event_in_past` |
| `test_published_event_limits_changes` | Changing the start time gives 409 `event_locked` |
| `test_publish_twice_is_rejected` | 409 with code `already_published` |

**Commit:** `feat: add venues and events`

## Task 7: Public event listing

**You learn:** paging that stays stable, and testing an API against its own description.

**Files:** `catalogue/listing.py`, `catalogue/listing_routes.py`, `catalogue/ports.py`, `catalogue/repository.py`, `scripts/describe_api.py`, `packages/contracts/openapi.json`, `packages/contracts/src/schema.ts`, `packages/contracts/src/client.ts`

**Provides**

```python
@dataclass(frozen=True)
class EventFilters:
    city: str | None = None
    category: Category | None = None

# Separate from CatalogueService, so that the public side cannot reach drafts.
class EventListingService:
    async def list_published(self, filters: EventFilters, *, page: int,
                             page_size: int) -> Page[Event]: ...
    async def get_published(self, event_id: UUID) -> Event: ...
```

Events are sorted by start time, then ID. The TypeScript client is generated from the API description, and the automated checks fail if the two differ.

| Test | Expected result |
| --- | --- |
| `test_only_published_future_events_are_listed` | Drafts, cancelled and past events are absent |
| `test_filters_combine` | City and category both apply |
| `test_same_start_time_never_repeats_or_skips` | Reading all pages returns each event once |
| `test_page_limits` | Page 0 or size 51 gives 422 |
| `test_page_after_last_is_empty` | 200, no items, correct total |
| `test_draft_detail_is_not_found` | 404 |
| Schemathesis run | No undocumented responses or server errors on any route |

**Commit:** `feat: add public event listing`

## Task 8: Web app and design system

**You learn:** server and client components, nested layouts, and reusable components.

**Files:** `apps/web/src/app/layout.tsx`, `src/app/organiser/layout.tsx`, one page each for the public, account, organiser and admin areas, `src/components/*`, `src/lib/api.ts`, `src/lib/session.ts`, `src/lib/current-user.tsx`, `src/proxy.ts`, `.storybook/*`, `apps/web/Dockerfile`

**Provides**

```ts
export async function getCurrentUser(): Promise<CurrentUser | null>
export async function requireUser(returnTo: string, role?: Role): Promise<CurrentUser>  // redirects when not allowed
export function useCurrentUser(): CurrentUser | null
export function useApi(): ApiClient  // tests pass their own
export class ApiError extends Error { code: string; status: number; requestId: string | undefined; fields: Record<string, string> }
```

**Components:** Button, TextField, TextAreaField, SelectField, DateTimeField, Table, Pagination, StatusBadge, Dialog, Skeleton, EmptyState, ErrorState, PageHeader, Poster. Each has a Storybook page showing its normal, loading, disabled and error states where they apply. They use the browser's own dialog and form controls, so no component library is needed yet.

**Visual direction,** chosen by the owner from three designs: a mix. Events look like posters, and their category decides the colour and pattern. The event list gets a strip of dates in task 9, and choosing seats gets the plan of the hall in stage 2.

The API remains the real gatekeeper; hiding a page in the browser is only for convenience. Each private page checks the visitor itself, because Next.js keeps a layout while people move between its pages.

| Test | Expected result |
| --- | --- |
| `redirects signed-out visitors to sign-in` | The original page is remembered |
| `shows forbidden page to customers in admin area` | No admin data is requested |
| `sends CSRF token on changes` | Header present on POST and PATCH, absent on GET |
| Dialog story | Focus stays inside, then returns to the button that opened it |
| Pagination story | Screen readers announce the current page |
| Storybook accessibility run | No axe violations |

**Commit:** `feat: add web app and design system`

## Task 9: Event pages

**You learn:** server rendering, streaming with Suspense, loading skeletons and error boundaries.

**Files:** `src/app/(column)/page.tsx`, `src/app/events/[id]/page.tsx`, `src/features/events/*`, `src/lib/event-filters.ts`, `src/lib/time.ts`; in the API `catalogue/listing.py`, `listing_routes.py`, `repository.py` and `aasan/seed.py`

Filters and page number live in the web address, so a filtered list can be shared. Descriptions are shown as plain text. The event list and the event itself are in the first HTML, so they need no JavaScript. Only the other events in the same city are streamed in later.

The strip of dates needs `GET /events/days`, `GET /events/cities` and a `date` filter. The day is the one on the calendar at the venue. It is saved with the event, because not every database knows every time zone.

| Test | Expected result |
| --- | --- |
| `test_day_filter_uses_the_calendar_at_the_venue` | 00:30 in Mumbai belongs to the new day |
| `test_old_time_zone_names_work` | `Asia/Calcutta` cannot break the list, even if the database does not know it |
| `lists events without JavaScript` | Event titles are in the first HTML response |
| `changing a filter returns to page 1` | The address updates |
| `shows venue time and its zone` | “7:30 pm IST” even when the visitor is elsewhere |
| `shows script tags as text` | `<script>` in a description does not run |
| `does not wait for the other events` | The event is readable while the rest loads |
| `empty results explain what to do` | A “Clear filters” button appears |
| `failed request offers retry with request ID` | The rest of the page still works |

**Commit:** `feat: add event pages and sample events`

## Task 10: Organiser and admin screens

**You learn:** forms with shared validation, and handling a session that ends mid-task.

**Files:** `src/app/account/organiser/page.tsx`, `src/app/organiser/events/page.tsx`, `src/app/organiser/events/new/page.tsx`, `src/app/organiser/events/[id]/page.tsx`, `src/app/organiser/venues/page.tsx`, `src/app/admin/organisers/page.tsx`, `src/features/events/EventForm.tsx`, `src/features/events/event-schema.ts`, `src/features/organisers/ReviewTable.tsx`, `src/features/venues/VenueForm.tsx`, `src/features/forms/ApiForm.tsx`, `src/features/forms/ConfirmAction.tsx`, `src/lib/drafts.ts`

**Provides:** `eventSchema`, a Zod schema with the same limits as `EventDraft`, and `EventForm({ initial, venues, onSubmit })`, used for both creating and editing. `ApiForm` holds the behaviour that every form shares, so each form only lists its fields. `ConfirmAction` does the same for buttons that ask first.

**Drafts:** typed text is kept in `sessionStorage` only when the API answers that the session ended. It belongs to one person and one tab, is given back once, and is removed on sign-out or when somebody else signs in.

**Known limit:** the double-click lock works in one tab. A request that is repeated by the network can still create two drafts. Stage 2 adds idempotency keys, which solve this in the API.

| Test | Expected result |
| --- | --- |
| `shows errors beside fields` | Focus moves to the first problem |
| `shows API field errors in the form` | A `venue_id` error appears beside Venue |
| `keeps typed text when session ends` | After signing in again, the form is still filled |
| `double click creates one event` | One request is sent |
| `reject requires a reason` | The dialog stays open until one is given |
| `publish asks for confirmation` | It names what can no longer change |
| `limits match the API` | Schema limits equal those in `openapi.json` |

**Commit:** `feat: add organiser and admin screens`

## Task 11: Full test, sample data and release

**You learn:** testing the whole system as a user, and releasing a version.

**Files:** `tests/e2e/*.spec.ts`, `apps/api/src/aasan/sample_accounts.py`, used by `seed.py`, `README.md`, `docs/lessons/01-foundations.md`, `docs/decisions/0001-modular-application.md`, `0002-server-side-sessions.md`, `0003-organiser-approval.md`

`make up` starts everything and `make seed` adds a customer, an organiser and an admin to the 40 events from task 9. The sample accounts exist only in the local setup, and `seed.py` refuses to run in any other environment.

| Test | Expected result |
| --- | --- |
| `customer signs in, browses and signs out` | Works in Chromium |
| `organiser applies, admin approves, organiser publishes` | The event appears publicly; MFA is requested |
| `organiser cannot open another's event` | Not found, in the browser and through the API |
| `main pages pass accessibility checks` | No axe violations |
| `seed refuses production` | Exits with an error and adds nothing |

**Sample accounts** have fixed IDs. Keycloak forgets them on `make down`, but our database does not, so the same organiser is found again after the next `make seed`.

**Finish:** merge, confirm the checks pass on `main`, then tag `stage-01`.

**Commit:** `feat: add end-to-end tests, sample data and lesson`

## Problems most likely to bite

The design does not spell these out, so each has its own test.

| Situation | What should happen | Task |
| --- | --- | --- |
| Two browser tabs renew the same session together | Both keep working | 4 |
| The session ends while someone fills in a long event form | They sign in again and their text is still there | 10 |
| Keycloak goes down while people are signed in | They see a temporary error and are not signed out | 4 |
| Two admins approve the same organiser together | One decision and one audit entry | 5 |
| An event time falls in an hour skipped by a clock change | The organiser is asked for a valid time | 6 |

## Schedule

Stage 1 fits 10 hours over five weekdays, starting Monday 4 January 2027.

| Day | Tasks | Your 2 hours |
| --- | --- | --- |
| Monday | 1 and 2 | Start the project; read the module layout, errors and migrations |
| Tuesday | 3 and 4 | Follow one sign-in from browser to Redis |
| Wednesday | 5, 6 and 7 | Read the ownership checks and try the API |
| Thursday | 8, 9 and 10 | Use the screens; compare server and client components |
| Friday | 11 | Break it, answer the questions, tag the stage |

The visual direction in task 8 is best chosen before Thursday.

## Break it on purpose

1. Sign in as one organiser and try to open and publish another organiser’s event.
2. Stop Keycloak while signed in, wait for the access token to expire, then load a page.
3. Remove the ownership check from the code and confirm that a test fails.
4. Send a change request without the CSRF token.

## Exit check

- [ ] A fresh copy of the repository starts with `make up`
- [ ] All access tests pass, and no scan reports a high-severity problem
- [ ] The owner can explain why tokens stay out of the browser
- [ ] The owner can explain what stops one organiser editing another’s event
- [ ] The owner can explain why business rules do not import FastAPI
- [ ] `stage-01` is tagged
