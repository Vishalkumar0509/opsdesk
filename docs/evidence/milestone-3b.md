# Milestone 3B Evidence — Team-Lead Dashboard

## Scope and approved decisions

The dashboard is available to all four approved roles and uses the existing incident visibility boundary: Employees see only their reported incidents; Responders and Team Leads see the single team's incidents; Administrators see the initial organisation's incidents. Employees receive no responder workload. Other authorized roles receive every active Responder, including those with zero open incidents. SLA totals count response and resolution milestones individually. Open incidents are New, Triaged, In Progress, and Waiting; Resolved and Closed are excluded.

## Implementation

`GET /api/dashboard/` returns zero-filled status and priority distributions, incident/open/unassigned counts, individual SLA at-risk and breached milestone counts, authorized responder workload, and the ten newest scoped activity events. The backend applies role validation and filters employee data before aggregation. The frontend renders summary metrics, distributions, authorized workload, activity, loading, error, empty, and session-expired states; it also suppresses workload for Employees if the response unexpectedly includes it.

Dashboard lazy breach persistence is a single atomic conditional update restricted to scoped incident IDs, `PENDING` state, and `deadline < now`; `breached_at` is copied from the original deadline. Terminal milestones do not match the update. At-risk calculation iterates one query of pending milestones using the existing `max(20% of target, 15 minutes)` formula. No per-incident SLA query or incident-row lock is used by the dashboard helper. M3A single-incident SLA paths remain unchanged.

## Verification

### Codex-side SQLite/backend

- `backend/.venv/Scripts/python.exe manage.py check` — passed; no issues.
- `python manage.py makemigrations --check --dry-run` using SQLite settings — no changes detected.
- Full Django suite using in-memory SQLite through the repository settings harness — **55/55 tests passed**; test database created and destroyed. Coverage includes all approved roles, unsupported-role denial, Employee incident/activity/workload privacy, active responder workload including zero-open responders, empty metrics, counts and open-state rules, SLA threshold/deadline/terminal/idempotency behavior, recent activity scope/order/limit, and query count stability as incident volume grows, in addition to existing M3A tests.
- `python -m compileall -q .` from the backend directory — passed.
- `git diff --check` — passed; Git emitted line-ending conversion warnings for files configured for LF-to-CRLF conversion.
- PostgreSQL — not run from Codex; WSL Docker Compose verification is recorded separately below.

### WSL Docker Compose/PostgreSQL backend

- Django system check — passed.
- `python manage.py makemigrations --check --dry-run` — passed.
- Full backend suite — **55/55 tests passed** against the Compose PostgreSQL configuration; the test database completed its test lifecycle successfully.
- `python -m compileall` — passed.
- `git diff --check` — passed.

### Frontend

- WSL Docker Compose `npm test` (Vitest) — **5/5 tests passed**. The five dashboard test areas cover metrics/distributions/workload/activity, Employee workload privacy, loading/authentication, request errors/empty data, and forbidden responses.
- WSL Docker Compose `npm run build` — Vite production build completed successfully.

The earlier Codex frontend attempts remain unverified because Vite received `EPERM` while writing temporary configuration under `frontend/node_modules/.vite-temp`; the later WSL Docker results above passed. Those milestone results are historical; later hosted CI and production deployment/health evidence is documented in [`README.md`](README.md) and [`production-configuration.md`](production-configuration.md).

## Limitations and follow-up

At-risk dashboard calculation currently loads all visible pending SLA milestones into application memory. This is an MVP scalability limitation to revisit as incident volume grows. No scheduler or exact-time background SLA breach processing is implemented; overdue breach persistence occurs lazily when dashboard/SLA reads or workflow mutations run. No concurrency testing or production-scale performance testing was performed. This milestone did not include CI or production verification; later evidence is indexed in [`README.md`](README.md) and [`production-configuration.md`](production-configuration.md).
