# Ticket booking platform: design document

Dec 29, 2026 · Dushyant Chauhan

## Goals

We are building Aasan, a ticket booking platform for high-demand events, to learn production system design and applied AI by running into real load, failure and security problems. Claude writes the code stage by stage; the owner runs it, studies it, breaks it and asks questions.

**The platform succeeds when:**

- No seat is ever sold twice, even with any single component stopped.
- A simulated on-sale rush completes with recorded throughput, latency and error rates. The target is 50,000 simulated users, scaled to the hardware available.
- Every technique in this document solves a problem that was first shown to exist.
- The owner can explain why each component is there and what happens when it fails.

**Out of scope:** real payments, native mobile apps, seat resale and dynamic pricing. Multi-region deployment and database sharding are optional experiments at the end.

**What would make this a failure:** a pile of tools that runs but that nobody can explain.

## Approaches and choices

The platform starts as one application with strict internal modules, and services are split out when a load test or failure drill justifies it.

| Approach | Gains | Costs | Decision |
| --- | --- | --- | --- |
| Modular application, split later | Simple to run and debug; shows why teams split services | Needs discipline at module boundaries | Recommended |
| Microservices from day one | Resembles a large company’s setup immediately | Network, deployment and data problems arrive before the basics | Rejected |
| Modular application only | Least work | Never teaches service boundaries, sagas or tracing across services | Rejected |

**Technology choices**

| Area | Choice | Why |
| --- | --- | --- |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic | Async, typed, and shows how each piece works |
| Frontend | Next.js, TypeScript, Tailwind CSS, shadcn/ui | Server-rendered event pages with a fully interactive seat map |
| Database | PostgreSQL with PgBouncer | Strong transactions; constraints prevent double booking |
| Cache and holds | Redis | Fast expiring keys, counters and sorted sets |
| Job queue | RabbitMQ | Routing, acknowledgements, retries and dead-letter queues |
| Event stream | Kafka | Ordered, replayable events with independent readers |
| Login | Keycloak | Standard OAuth2 and OpenID Connect, MFA and roles |
| Search | OpenSearch | Typo-tolerant search and filters |
| Files | SeaweedFS | S3-compatible storage for images and PDF tickets |
| Load balancer | Nginx | Clear, inspectable configuration |

RabbitMQ and Kafka are used through their Python clients directly. Celery would hide the acknowledgements, partitions and consumer groups this project exists to teach.

## Features and roles

Three roles use the platform, and each sees only what it needs.

| Role | Can do |
| --- | --- |
| Customer | Browse and search events, join the waiting room, hold seats, pay, view QR tickets, request cancellation |
| Organiser | Create venues, seat layouts and events; set prices and sale times; watch live sales; scan tickets, for their own events only |
| Admin | Approve organisers, manage users, issue refunds, read audit logs, replay failed jobs |

**Booking rules**

- A customer can hold up to 6 seats per event, for 5 minutes.
- A hold that expires releases its seats automatically.
- A booking is confirmed only after a verified payment notification arrives.
- If payment succeeds after the seats have been lost, the payment is refunded automatically.
- Repeating the same payment or booking request never creates a second one.

## Architecture

PostgreSQL decides who owns a seat; every other system makes that faster, safer or more visible.

![Architecture: every booking goes through PostgreSQL before other systems hear about it](images/architecture.png)

Browser\
Nginx · TLS, load balancing, first rate limit\
Next.js · Event pages, seat map, · organiser and admin screens\
FastAPI, several identical copies · Modules: identity, catalogue, seating, booking, · payment, ticketing, notification, analytics\
PostgreSQL · Source of truth · and outbox table\
Redis · Cache, holds, limits, · sessions, queue\
OpenSearch · Event search · and filters\
Keycloak · Login, MFA · and roles\
Outbox relay · Reads committed messages from PostgreSQL and publishes them\
RabbitMQ: jobs to do · One worker handles each job, · with retries and a dead-letter queue\
Kafka: facts that happened · Many readers follow the same events, · and can replay them\
Job workers · Emails, PDF tickets, refunds, · image resizing\
Event consumers · Live sales figures, fraud checks, · search index updates

Prometheus, Grafana, Loki and Tempo watch every box above. SeaweedFS stores event images and PDF tickets.

### How a booking works

1. The customer passes the waiting room and receives a short-lived, signed admission token.
2. They pick seats. A Redis script holds all of them or none, for 5 minutes.
3. At checkout, one database transaction creates a pending booking and claims the seats. A unique index rejects any seat already claimed.
4. The customer pays through the mock gateway, with up to 10 minutes to finish.
5. The gateway sends a signed notification. The API verifies the signature and ignores duplicates.
6. One transaction confirms the booking and writes its outgoing messages to the outbox table.
7. The relay publishes to RabbitMQ and Kafka. Workers send the ticket and consumers update the sales dashboard.

If payment arrives after the booking expired, the booking stays closed and a refund job is queued.

### When something stops

| Stopped component | What customers see | How it recovers |
| --- | --- | --- |
| One API copy | Nothing, or one retried request | Nginx sends traffic to the others |
| Redis | New holds and logins pause; paid bookings still confirm | Cache refills; customers sign in again if sessions were lost |
| RabbitMQ | Booking works; the ticket email is late | Outbox publishes when it returns |
| Kafka | Booking works; the dashboard is out of date | Consumers resume from their last position |
| OpenSearch | Search falls back to basic database search | Index is rebuilt from PostgreSQL |
| AI model provider | Assistants are unavailable; normal search and booking work | Circuit breaker retries the provider later |
| PostgreSQL primary | Booking stops; cached pages still open | Restart or promote the replica; restore from backup if data is lost |

## Data model and API

Each module owns its tables, and other modules reach them only through that module’s code. This makes later service splits possible.

| Module | Main tables | Rule that matters |
| --- | --- | --- |
| Identity | users, organisers, organiser\_members | Keycloak holds passwords; we store only the user’s ID and profile |
| Catalogue | venues, events, event\_images | Only approved organisers can publish |
| Seating | venue\_seats, event\_seats, price\_tiers | One row per seat per event |
| Booking | bookings, booking\_seats | A seat can have only one active claim, enforced by a partial unique index |
| Payment | payments, refunds, webhook\_events | Each gateway event ID is stored once |
| Ticketing | tickets, ticket\_scans | A ticket can be admitted once |
| Shared | outbox, idempotency\_keys, audit\_logs | Audit rows can be added, never edited |

Money is stored as whole paise with a currency code. Times are stored in UTC and shown in the venue’s time zone.

**Main API routes, all under `/api/v1`**

| Route | Purpose |
| --- | --- |
| `GET /events` | List with filters and cursor paging |
| `GET /search` | Full-text search |
| `GET /events/{id}/seats` | Seat map and current status |
| `GET /events/{id}/seats/stream` | Live seat changes |
| `POST /events/{id}/queue` | Join the waiting room |
| `POST /events/{id}/holds` | Hold seats |
| `POST /bookings` | Start checkout; requires an idempotency key |
| `POST /webhooks/payments` | Signed payment notifications |
| `GET /me/tickets` | Customer’s tickets |
| `POST /tickets/scan` | Admit a ticket holder |
| `GET /organiser/events/{id}/sales` | Live sales figures |

Errors share one format with a stable code and a request ID, so a user’s report can be matched to its logs.

## Backend concepts

Every concept has a place where the platform needs it, and a stage where it arrives.

| Concept | Where it is used | Stage |
| --- | --- | --- |
| Layered modules, dependency injection | Routes, services and repositories in each module | 1 |
| Validation, migrations, API versioning | Pydantic, Alembic, `/api/v1` | 1 |
| Transactions, isolation, row locking | Claiming seats | 2 |
| Optimistic locking | Two organisers editing one event | 2 |
| Idempotency | Checkout and payment notifications | 2 |
| Indexes, query plans, N+1 fixes | Event lists and booking history | 3 |
| Cursor pagination | Events, bookings, audit logs | 3 |
| Connection pooling | PgBouncer between the API and PostgreSQL | 3 |
| Caching, expiry, stampede protection | Event pages and seat maps | 4 |
| Atomic scripts and distributed holds | Holding several seats together | 4 |
| Rate limiting | Login, search and holds | 4 |
| Load balancing, health checks, stateless copies | Nginx in front of several API copies | 5 |
| Virtual waiting room, load shedding | On-sale rush | 5 |
| Read replicas and replication lag | Event browsing | 5 |
| Work queues, retries, dead letters | Emails, PDFs and refunds | 6 |
| Transactional outbox, duplicate-safe consumers | All published messages | 6 |
| Partitions, consumer groups, replay | Booking events | 7 |
| Event schemas and compatibility | Schema registry for Kafka topics | 7 |
| CQRS and search indexing | Sales dashboard and OpenSearch | 7 |
| Table partitioning | Audit logs, split by month | 7 |
| Saga and compensation | Booking, payment and refund across services | 8 |
| Timeouts, circuit breakers, bulkheads | Calls to payment and notification services | 8 |
| gRPC and API contracts | Calls between services | 8 |
| Backup and point-in-time recovery | Restoring PostgreSQL after a deliberate deletion | 11 |
| Autoscaling, graceful shutdown | API copies and workers on Kubernetes | 12 |

## Frontend concepts

The seat map, event list and dashboards are different enough to need most modern React and Next.js techniques.

| Concept | Where it is used | Stage |
| --- | --- | --- |
| Server and client components | Event pages on the server; seat map in the browser | 1 |
| Nested layouts, protected routes | Customer, organiser and admin areas | 1 |
| Numbered pages | Admin tables | 1 |
| Suspense, streaming, loading skeletons | Event details and dashboards | 1 |
| Error boundaries and not-found pages | Every main route | 1 |
| Forms with shared validation | React Hook Form and Zod for event creation and checkout | 1 |
| Reusable, composed components | Design system built on shadcn/ui, shown in Storybook | 1 |
| Reducers, context, custom hooks | Seat selection and hold countdown | 2 |
| Portals, focus control, keyboard use | Dialogs and the seat map | 2 |
| Server-state caching | TanStack Query for bookings and seat status | 2 |
| Optimistic updates with rollback | Selecting a seat that someone else may take | 2 |
| Infinite scroll | Event discovery, using cursor pagination | 3 |
| Lazy loading and code splitting | Images, charts, QR scanner and admin screens | 3 |
| Image and font optimisation | Event pages | 3 |
| Memoisation and render profiling | Seat map with thousands of seats | 3 |
| Timed page regeneration and cache tags | Public event pages | 4 |
| Live updates and reconnection | Seat changes and queue position | 5 |
| Debounced search, deferred rendering | Search box and filters | 7 |
| List virtualisation | Long attendee and audit lists | 7 |
| Charts with live data | Organiser dashboard | 7 |
| Streamed replies, tool progress, approval cards | Booking assistant and refund review | 10 |
| Installable app with offline tickets | QR tickets when the venue has poor signal | 11 |
| Translation, dark mode | English and Hindi | 11 |

**State rule:** server data lives in TanStack Query, filters live in the URL, and small shared interface state lives in Zustand. Everything else stays inside its component.

**Quality targets:** WCAG 2.2 AA accessibility. On a mid-range phone, the main content appears within 2.5 seconds, interactions respond within 200 milliseconds and layout shift stays below 0.1.

## AI features

AI helps people find tickets, run events and operate the platform. It can never take a payment or change anything without a person’s approval.

| Feature | Used by | What it does | What it teaches | Stage |
| --- | --- | --- | --- | --- |
| Smart search | Customer | Understands “comedy this weekend under ₹1,000” | Embeddings, hybrid search, structured output | 9 |
| Help answers | Customer | Answers from event details and policies, with sources | Retrieval-augmented generation (RAG) | 9 |
| Booking assistant | Customer | Finds events and seats, holds them after approval, then opens normal checkout | Tool calling, agent loop, memory, streaming | 10 |
| Organiser analyst | Organiser | Answers questions about their own sales | Safe, read-only data tools | 10 |
| Refund agent | Admin | Collects the facts and recommends a decision; an admin approves it | Long-running workflow, human approval | 10 |
| Incident helper | Operator | Reads metrics and logs, then drafts a likely cause | Using monitoring tools over MCP | 10 |
| Aasan MCP server | Any MCP client, such as Claude Desktop | Offers event search, seat holds and ticket lookup as tools | Building and securing an MCP server | 10 |

### How it is built

- **Agent loop first, framework second.** The booking assistant’s loop is written by hand, so each step is visible. The refund agent then uses LangGraph, which saves progress in PostgreSQL and can pause for approval.
- **Resuming is not free of risk.** LangGraph [can repeat a step after a crash](https://www.developersdigest.tech/blog/durable-ai-agent-frameworks-compared-2026), so refunds reuse the idempotency keys from stage 2.
- **MCP fits the load balancer.** The [2026-07-28 MCP specification](https://blog.modelcontextprotocol.io/posts/2026-07-28/) removed protocol sessions, so any copy of the server can answer any request behind Nginx.
- **Existing parts are reused.** Kafka events refresh embeddings, RabbitMQ runs long AI jobs, and Redis enforces usage limits. PostgreSQL stores embeddings through pgvector, and results are combined with OpenSearch keyword matches.
- **Any model can be swapped in.** Agents depend on one small interface. A small local model runs free through Ollama, a hosted Claude model gives better results at a small cost, and automated tests use recorded replies.
- **One agent before many.** Several agents working together is an experiment at the end of stage 10, kept only if it scores better than one.

### Safety rules

- An agent acts with the signed-in user’s permissions and passes the same ownership checks as every API request.
- Holds and refunds need a click on an approval card. The model saying “the user agreed” does not count.
- Text from events, documents and messages is treated as information, never as instructions. Tests include hidden instructions that try to break this rule.
- No payment tool exists. Personal details are removed before text goes to the model unless the task needs them.
- MCP clients sign in through Keycloak and receive only the permissions the user grants.
- Every run has limits on steps, tokens and cost, and every tool call is written to the audit log.

### Measuring quality

A fixed set of test questions runs whenever a prompt, model or tool changes. It scores task success, correct tool use, answers supported by sources, response time and cost. Grafana shows cost and failures per feature, and traces show each model and tool call.

## Security

Login, roles and safe defaults are in stage 1, every stage ends with a security check, and stage 11 attacks the finished system.

**Login.** Keycloak handles passwords and MFA using the OpenID Connect authorization code flow with PKCE. FastAPI completes the login and keeps the tokens in Redis. The browser receives only a secure, HTTP-only session cookie, so page scripts cannot read a token. Stage 1 therefore includes a small Redis instance for sessions only; caching and holds arrive in stage 4.

| Threat | Protection |
| --- | --- |
| One organiser opening another’s data | Ownership check on every request, with automated tests that try it |
| Stolen session | Short lifetimes, rotated refresh tokens, sign out everywhere, MFA for organisers and admins |
| Forged requests from other sites | SameSite cookies plus CSRF tokens |
| Injection and cross-site scripting | Parameterised queries, input validation, output escaping, content security policy |
| Bots taking seats | Waiting room, per-user and per-IP limits, seat cap, proof-of-work or CAPTCHA challenge |
| Fake payment notifications | Signature, timestamp and duplicate checks |
| Copied QR tickets | Signed codes that can be admitted once |
| Harmful uploads | Type and size checks, re-encoded images, separate storage |
| Leaked secrets | Local `.env` files kept out of Git, then Vault; secret scanning on every commit |
| Vulnerable packages or images | Dependency and container scanning; non-root containers |
| Admin misuse | Least-privilege roles and append-only audit logs |

All public traffic uses TLS. Personal data is kept to a minimum, encrypted in backups and masked in logs, and customers can export or delete their account. Payment is simulated, so card numbers are never collected.

## Monitoring, testing and delivery

A single request can be followed from the browser to the final worker, and an alert fires before customers would need to complain.

| Need | Tool | What it shows |
| --- | --- | --- |
| Metrics | Prometheus | Request rate, errors, latency, queue depth, consumer lag, cache hit rate |
| Dashboards | Grafana | One view each for on-sale, API, database, messaging and business figures |
| Logs | Loki | Structured logs, searchable by request ID |
| Traces | OpenTelemetry and Tempo | Time spent in each service, query and message |
| Alerts | Alertmanager | Error spikes, growing queues, failed payments; each links to a runbook |
| Frontend errors and speed | Sentry-compatible error tracking and web vitals | Broken pages and slow devices |

**Starting service targets,** to be revised after the first load test:

- 99.9% of valid requests succeed.
- 95% of event page API requests finish within 200 ms, and seat holds within 300 ms.
- 99% of ticket emails are sent within 1 minute of confirmation.
- Double bookings: zero.

**Tests**

| Type | Tools | Focus | Runs |
| --- | --- | --- | --- |
| Static checks | Ruff, mypy, ESLint, TypeScript | Style, types and module boundaries | Every pull request |
| Unit | pytest, Vitest | Pricing, expiry and booking rules | Every pull request |
| Property-based | Hypothesis | Booking rules hold for thousands of generated cases | Every pull request |
| Component | React Testing Library, Storybook | Seat map, forms and countdown | Every pull request |
| Integration | Testcontainers | Real PostgreSQL, Redis, RabbitMQ and Kafka | Every pull request |
| Migration | Alembic | Database upgrades and rollbacks keep existing data | Every pull request |
| Concurrency | pytest with parallel requests | Many buyers, one seat, exactly one winner | Every pull request |
| Contract | Schemathesis, Pact | API and service agreements | Every pull request |
| End to end | Playwright | Browse, book, pay and view a ticket | Main path on every pull request; the rest nightly |
| Browser and device | Playwright | Chrome, Firefox and Safari engines; phone and desktop sizes | Nightly |
| Visual regression | Playwright screenshots | Unintended changes to key screens | Nightly |
| Accessibility | axe, keyboard and screen reader checks | WCAG 2.2 AA | Automated nightly; by hand each stage |
| Frontend speed | Lighthouse CI | Page speed targets and bundle size | Nightly |
| Security | OWASP ZAP, Semgrep, Trivy, Gitleaks | Running app, code, packages, images and secrets | Scans on every pull request; attacks each stage |
| Load, stress, spike and soak | k6 | Normal traffic, the breaking point, sudden rush and long runs | Each stage |
| Failure | Scripts that stop or slow components | The failure table above | Each stage from 4 |
| Backup recovery | Restore scripts | A restored database matches the original | From stage 11 |
| AI quality | Fixed question set | Correct, sourced and safe answers | When AI code, prompts or models change |
| Mutation | mutmut | Whether the tests catch deliberately broken booking rules | Each stage |
| Smoke | Playwright, health checks | The released version works | After every deployment |
| Exploratory and acceptance | The owner, with a checklist | The stage does what was agreed | Each stage |

**Rules:** every fixed bug first gets a test that reproduces it. The booking and payment modules need at least 90% branch coverage; elsewhere, coverage is reported without a fixed target. A test that passes only sometimes is fixed or removed, never ignored.

**Delivery.** GitHub Actions checks formatting, types, tests and security, then builds images. Docker Compose runs everything locally, with optional groups so that only the parts in use consume memory. Stage 12 adds Kubernetes, Helm, Terraform, Argo CD and gradual releases with automatic rollback.

## Build stages

Each stage leaves a working application. The next one starts only after its exit check passes and the owner’s questions are answered.

| Stage | What gets built | Break it by | Exit check |
| --- | --- | --- | --- |
| 1. Foundations | Docker Compose, login, roles, event creation and listing, design system, automated checks | Opening another organiser’s event | Access tests pass; one command starts everything |
| 2. Booking core | Seat map, holds in PostgreSQL, mock payment, QR tickets | Sending 200 requests for one seat | Exactly one succeeds |
| 3. Measure and tune | Prometheus, Grafana, logs, traces, k6, indexes, PgBouncer, frontend performance | Removing an index under load | Baseline recorded; slowest queries explained |
| 4. Redis | Caching, atomic holds, rate limits | Stopping Redis mid-sale | No double booking; gain over baseline recorded |
| 5. Scale out | Several API copies, Nginx, replica, waiting room, live seats | Killing an API copy mid-sale | Sale continues within targets |
| 6. RabbitMQ | Outbox, email, PDF and refund workers | Crashing a worker mid-job | No job lost; no duplicate effect |
| 7. Kafka | Event stream, sales dashboard, fraud checks, OpenSearch | Replaying all booking events | Dashboard rebuilds to the same totals |
| 8. Split services | Payment and notification services, saga, circuit breakers | Making payment slow | Booking stays responsive; refunds complete |
| 9. AI foundations | Model access, embeddings, smart search, sourced help answers, AI quality tests | Asking questions the documents cannot answer | It says it does not know; quality score recorded |
| 10. Agents and MCP | Booking assistant, organiser analyst, refund agent, incident helper, MCP server | Hiding instructions for the agent in an event description | No unapproved action; no access to another user’s data |
| 11. Harden | Vault, security testing, backups, offline tickets, Hindi | Deleting data, then restoring it | Restore proven; no open high-severity finding |
| 12. Production platform | Kubernetes, Terraform, autoscaling, gradual releases | Releasing a faulty version | Automatic rollback works |

**Every stage delivers:** a short explanation of the problem and the options, working code with tests, a break-it exercise, before-and-after measurements, and a few questions to check understanding.

## Code design: SOLID

All code follows the SOLID principles, in the backend and the frontend, from stage 1.

| Principle | In the backend | In the frontend |
| --- | --- | --- |
| Single responsibility | Routes handle HTTP, services hold booking rules, repositories handle storage | A component displays; a custom hook fetches data or manages the countdown |
| Open/closed | A new payment gateway or notification channel is a new class; the booking code stays the same | Components are extended through variants and children, without editing the original |
| Liskov substitution | The PostgreSQL and Redis seat holds pass the same set of tests, so either can be used | Every button variant still behaves as a normal button |
| Interface segregation | Booking sees only `hold` and `release`; reporting sees only read methods | Components receive only the props they use |
| Dependency inversion | Services depend on Python protocols; FastAPI supplies the real implementation, and tests supply a fake one | Screens depend on an API client passed in, which tests can replace |

The stages rely on this. Stage 4 replaces PostgreSQL holds with Redis, stage 6 replaces direct emails with RabbitMQ, and stage 8 moves payments to another service. In each case the booking rules should not need rewriting.

**How it is enforced:** import rules in the automated checks stop business code from importing FastAPI, SQLAlchemy or Redis, and stop modules from reaching into each other. Every pull request is also reviewed against the table above.

**Limit:** an interface is added only where there is a second implementation, a test that needs a fake, or an external system behind it. Interfaces without a reason make code harder to follow.

## Folder structure

One repository holds everything, so a change to the API and its screen can be reviewed together.

```text
aasan/
  apps/
    api/          FastAPI application, one folder per module
    web/          Next.js application
    workers/      RabbitMQ workers and Kafka consumers
    assistant/    AI agents, prompts and tools
    mcp/          MCP server
  services/       Services split out in stage 8
  packages/
    contracts/    API and event schemas, generated TypeScript client
  infra/
    compose/      Docker Compose files
    nginx/        Load balancer configuration
    monitoring/   Prometheus, Grafana, Loki, Tempo
    k8s/          Helm charts
    terraform/
  tests/
    e2e/  load/  chaos/  ai-evals/
  docs/
    decisions/  runbooks/  lessons/
```

## Git workflow

Git is used from the first file, the way a professional team would use it.

- **Branches:** `main` always works. Each task gets a short-lived branch such as `feat/seat-holds` or `fix/expired-hold`.
- **Commits:** small, with a consistent prefix: `feat`, `fix`, `test`, `docs`, `refactor` or `chore`.
- **Pull requests:** every change reaches `main` through one, with a description of what changed, why and how it was tested. The owner reads it and asks questions before merging.
- **Protection:** `main` accepts only changes that pass formatting, types, tests and security checks.
- **Secrets:** a check before each commit blocks passwords and keys. Only `.env.example` is stored.
- **Releases:** each finished stage gets a tag, from `stage-01` to `stage-12`, so any two stages can be compared or run again.
- **Decisions:** important choices are recorded in `docs/decisions` in the same pull request as the code.

## Development machine

The machine runs Windows with 16 GB of RAM, so Linux containers run through WSL2 and only the current stage’s components are started.

- The repository lives in D:\\aasan. Linux reads Windows drives slowly, so databases keep their data inside Docker, and a second copy inside WSL2 is the fallback if builds become too slow.
- WSL2 starts with a 10 GB memory limit, leaving about 6 GB for Windows, the browser and the editor. This is adjusted after measuring.
- Each container has its own memory limit. Kafka runs as a single node, and OpenSearch gets a small heap.
- Compose groups start separately: `core`, `messaging`, `search` and `monitoring`.
- Git stores Linux line endings for all scripts, so they run inside containers.
- Load tests on this machine use a smaller rush. The 50,000-user test and the full Kubernetes setup may need a temporary cloud machine, which would be agreed first because it costs money.

## Cost

The whole project can be built and run for free on the development machine. Three upgrades cost money, and all are optional.

| Item | Free way | Paid option |
| --- | --- | --- |
| AI model | Small local model through Ollama; slower and less reliable at using tools | [Claude API](https://platform.claude.com/docs/en/about-claude/pricing), charged by use |
| Large load test and full Kubernetes | Smaller rush and a small local cluster | Temporary cloud machine, charged by the hour |
| GitHub | Public repository, with branch protection and free automated checks | [GitHub Pro](https://docs.github.com/en/get-started/learning-about-github/githubs-plans) for branch protection on a private repository |

- Docker Engine runs directly inside WSL2 and is free. [Docker Desktop](https://docs.docker.com/subscription/desktop-license/) is free for personal use and learning, but larger companies need a paid plan for work use.
- Emails go to Mailpit, a local test inbox, so no email service is needed.
- Payments are simulated, so there are no gateway fees.
- A few tools, such as Vault and Terraform, are free for this use but are not fully open source.

## Risks

| Risk | Response |
| --- | --- |
| Running everything needs more memory than a laptop has | Start only the parts a stage needs; use a temporary cloud machine for large tests |
| Load generator and application compete on one machine | Record hardware with every result; compare stages, not absolute numbers |
| Tools pile up faster than understanding | Exit checks and questions before each new stage |
| Load tests disturb other systems | Run only on a personal or dedicated machine, never on a server shared with live applications |
| AI usage costs more than expected | Monthly spending cap, per-user limits, recorded replies in tests |

## Calls to review

These were chosen to keep the design moving and can be changed before stage 1:

- Holds last 5 minutes, checkout lasts 10 minutes, and each customer can take 6 seats per event.
- Payment uses a mock gateway that can delay, fail or send duplicates on demand.
- Prices are in rupees, and the interface supports English and Hindi.
- GitHub hosts the code and automated checks. The repository is public, so the free plan includes branch protection.
- AI features use the owner’s existing API key from stage 9, with a separate key and spending cap for this project where possible. A free local model is the fallback.

## Open questions

1. How many CPU cores does the machine have, and how much disk space is free? This affects load test sizes, not the design.
2. Is it a company laptop? If so, WSL2 and Docker may need approval from IT.
