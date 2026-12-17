# OpsDesk: Architecture Proposal

**Status:** Aligned to approved MVP decisions
**Target:** Single-organisation local demo; production deployment is not a one-month deliverable.

## Architecture

React/Vite serves the browser interface. Django REST Framework is the source of business rules and permissions. PostgreSQL stores incidents, comments, audit events, and SLA snapshots. Django session auth protects the browser API. Django Channels/WebSockets are optional; if omitted, the product remains fully usable through ordinary API requests and refresh. Docker Compose supports local reproducibility and GitHub Actions runs checks.

```text
Browser (React + Vite)
   | same-origin /api and auth paths; session cookie + CSRF token
   v
Django REST Framework ---- optional Django Channels/WebSocket
   |                              |
   v                              v
PostgreSQL                 Redis channel layer (only if realtime is added)

Docker Compose: local frontend/backend/database; optional Redis
GitHub Actions: test/build/security checks
```

The database is canonical. A socket event is a minimal notification to refetch current state; it never replaces HTTP authorization or durable records.

## Technology responsibilities

| Technology | Responsibility | MVP boundary |
| --- | --- | --- |
| React + Vite | Incident intake, queue/detail, comments/history, dashboard, role-aware controls and validation feedback | Presentation only; do not rely on hidden controls for access enforcement. |
| Django REST Framework | Session-authenticated API, validation, permissions, transition enforcement, priority/SLA rules, dashboard queries | Owns authoritative rules and returns safe, scoped data. |
| PostgreSQL | Users/roles, incidents, comments, activity, SLA targets and outcomes | UTC timestamps, constraints/indexes for queue access, migrations. |
| Django sessions + CSRF | Browser identity and request forgery protection | Host-only HttpOnly SameSite=Lax session cookie; secure flag in HTTPS deployment; CSRF token via standard cookie/bootstrap and request header. |
| Django Channels/WebSockets | Optional live incident change notification | Only after the core MVP is accepted; full visibility checks and HTTP fallback required. |
| Redis | Shared Channels layer if multi-process realtime is implemented | Optional service; not the incident store. |
| Docker Compose | Local app/database orchestration, health checks, persistent dev data, demo seed workflow | Redis only for socket stretch; local cookie settings isolated from deployment. |
| GitHub Actions | Backend tests, frontend checks/build, dependency/security checks | Keep workflow small and deterministic. |

Framework references: [React](https://react.dev/), [Vite](https://vite.dev/guide/), [Django REST Framework](https://www.django-rest-framework.org/), [Django Channels](https://channels.readthedocs.io/en/stable/), [PostgreSQL](https://www.postgresql.org/docs/), [Docker Compose](https://docs.docker.com/compose/), [GitHub Actions](https://docs.github.com/en/actions/).

## Permission and API boundary

Use the canonical matrix in [requirements.md](requirements.md). In short: Reporters can create incidents and read/comment on their own; Responders can operate on all incidents in the single team; Team Leads can do the same team operations and oversee the dashboard; Administrators have initial-organisation access and manage users. Only Responder, Team Lead, and Administrator can assign, set priority, or change status. Every API endpoint—including list filters, nested comments, history, dashboard aggregates, and optional socket subscription—must scope data before returning or mutating it. User management is Administrator-only.

Prefer same-origin browser requests through a Vite `/api` and auth-path proxy in local development. This avoids unnecessary cross-origin cookie configuration. Local-only settings may disable Secure for HTTP localhost; deployment must use HTTPS with Secure session and CSRF cookies, configured `CSRF_TRUSTED_ORIGINS`, `ALLOWED_HOSTS`, proxy SSL handling, and secrets outside source control. Do not enable wildcard credentialed CORS.

## Conceptual data model

- **User:** username/identity, password hash managed by Django, one role (`Employee/Reporter`, `Responder`, `Team Lead`, `Administrator`), active state, single-team membership for staff. Admin changes are audited.
- **Incident:** reference, title, description, category/service, reporter, nullable assigned responder, priority enum, status enum, created/updated/acknowledged/first-resolved timestamps.
- **SLA policy/config:** four configurable demonstration priority target pairs, version/effective timestamp. Defaults are Critical 15m/4h; High 1h/8h; Medium 4h/24h; Low 8h/72h. These are demo defaults, not industry standards.
- **SLA target revision:** incident, priority at revision, response/resolution duration, computed deadline, changed by, changed at, and reason/event reference. Initial targets are snapshotted at creation. Priority changes preserve before/after snapshots. Pending deadlines remain anchored to original incident creation time; completed/breached outcomes and their associated target snapshots are immutable.
- **SLA outcome:** separate durable milestone outcome for response and first resolution (`pending`, `met`, or `breached`), target snapshot used, and achieved/breach timestamp. A target revision cannot clear a prior `met` or `breached` value. Reopen does not replace first-resolution outcome.
- **Comment:** incident, author, plain-text public body, created timestamp. No internal visibility flag in MVP.
- **Activity event:** incident, actor, event type, timestamp, structured before/after values including priority and SLA target revisions. Commit state change and event in one transaction.

## Workflow and SLA rules

Canonical priority names, targets, statuses, response definition, at-risk threshold, and priority-change rule are specified in [requirements.md](requirements.md). The allowed status edges are `New → Triaged → In Progress`; `In Progress ↔ Waiting`; `In Progress/Waiting → Resolved`; `Resolved → Closed`; and `Resolved/Closed → In Progress` for reopen. No other transition is valid. Acknowledgement occurs only on the first `New → Triaged` transition, not assignment or comment. First resolution occurs at first entry to `Resolved` and is the resolution SLA measurement point.

Target deadlines are `created_at + configured duration` in elapsed UTC time, without pauses. Pending milestones recalculate against original `created_at` after a priority change, so the adjusted deadline can be immediately breached. Record that breach durably. A milestone already met/breached keeps its original outcome and target snapshot. At-risk is within max(20% of target duration, 15 minutes) of the active deadline. All state, history, and outcome changes are server-side and transactional.

## Security and operational risks

| Risk | Control |
| --- | --- |
| Cross-user/team incident disclosure | Queryset-level scope plus object permission checks on every API path; matrix-driven tests including direct IDs and dashboard aggregation. |
| CSRF/session configuration error | Django CSRF middleware, token bootstrap/header flow, HttpOnly session cookie, explicit localhost-only insecure cookie settings, HTTPS Secure deployment settings; test rejection of missing/invalid token. |
| Stored XSS or unsafe incident text | Length validation and escaped plain-text rendering; do not introduce rich text in MVP. |
| Priority change obscures an SLA miss | Immutable outcome and target snapshot records; append-only revision history; explicit tests for met/breached and pending cases. |
| Activity and main state diverge | Database transaction for mutation + event/outcome; rollback tests. |
| WebSocket access leak or delivery complexity | Optional; reuse session auth and role/incident visibility; send minimal IDs/event types; refetch through API; fallback to refresh. |
| Demo config leaks to deployment | Separate settings/environment; never deploy DEBUG or insecure local cookie flags; no secrets in repository. |
| Scope/time overruns | Approximately 80–100 focused-hour budget, scope freeze after week 1, realtime deferred unless core passes week-3 gate; recommendations remain deferred. |

## Quality gate

At minimum: role matrix and object-scope API tests; workflow edge tests; SLA target and boundary tests including priority change and sticky outcomes; frontend build; one full lifecycle end-to-end scenario; reproducible dashboard seed totals; session/CSRF checks; safe text rendering review; clean local startup. WebSocket tests are needed only if the optional feature is implemented. A real-data deployment additionally needs HTTPS, backup/restore, monitoring, retention policy, and operational ownership, so it is outside the demo gate.

## Remaining architecture choices

Only deployment hosting, backup/retention details for any future pilot, and whether there is enough time for the optional WebSocket slice remain open. Cookie authentication, roles, scope, priority names, demo targets, comment visibility, and priority-change behavior are decided in the requirements document.
