# OpsDesk

OpsDesk is an internal IT incident management platform MVP. It includes session-authenticated incident creation, role-scoped incident visibility, status/priority/assignment workflow, audit history, SLA tracking, and a role-scoped operational dashboard. WebSockets and integrations remain outside the current implementation.

## Prerequisites

- Docker Desktop with the Docker Engine running
- Docker Compose v2 (`docker compose`)
- Git

The frontend and backend run in containers; Node and Python do not need to be installed on the host for the documented Compose workflow.

## Local configuration

From the repository root, create a local environment file:

```sh
cp .env.example .env
```

PowerShell equivalent:

```powershell
Copy-Item .env.example .env
```

The example values are for local development only. `.env` is ignored by Git. Do not replace these with production secrets or commit a real `.env` file.

## Start the application

```sh
docker compose up --build
```

Compose builds and starts three isolated services: `opsdesk-m1-frontend`, `opsdesk-m1-backend`, and `opsdesk-m1-db`. PostgreSQL has a health check and persistent named volume `opsdesk_m1_postgres_data`; the backend waits until PostgreSQL is healthy and applies its initial migrations before starting Django. The frontend waits for the backend health check.

- Frontend: <http://localhost:5174>
- Backend health: <http://localhost:8001/api/health/>
- Health through the frontend proxy: <http://localhost:5174/api/health/>

The health response is `{"status":"ok","database":"ok"}` when the database is reachable. It returns HTTP 503 when the database check fails.

## Backend API foundation

- `GET /api/auth/csrf/` — obtain a CSRF token and cookie
- `GET /api/auth/me/` — current session user, or HTTP 401 when signed out
- `POST /api/auth/login/` — JSON `{ "username": "…", "password": "…" }`; requires the CSRF token header
- `POST /api/auth/logout/` — end the current session; requires the CSRF token header
- `POST /api/incidents/` — create an incident for the current user
- `GET /api/incidents/` — list incidents visible to the current user
- `GET /api/incidents/{id}/` — retrieve a visible incident
- `PATCH /api/incidents/{id}/status/` — change status using the approved workflow
- `PATCH /api/incidents/{id}/priority/` — change priority and revise pending SLA targets
- `PATCH /api/incidents/{id}/assignment/` — assign an active responder or send `null` to unassign
- `GET /api/incidents/{id}/activity/` — retrieve visible, read-only activity history
- `GET /api/incidents/{id}/sla/` — retrieve visible SLA deadlines, states, and target history
- `GET /api/dashboard/` — retrieve role-scoped incident and SLA metrics, responder workload where authorized, and the 10 newest visible activity events

The dashboard follows incident visibility: Employees see only their own incident metrics and activity; Responders and Team Leads see the single team's incidents; Administrators see the initial organisation's incidents. Employee responses and UI omit responder workload. Open incidents are New, Triaged, In Progress, or Waiting; Resolved and Closed are excluded. At-risk and breached SLA totals count response and resolution milestones separately, so one incident can contribute two milestones.

Incident creation accepts title, description, category, and optional affected service. Reporter identity is derived from the session; priority and status use server defaults. SLA targets are configurable through `OPSDESK_SLA_TARGETS`, a JSON mapping of priority to response and resolution seconds. The defaults are demonstration values, not industry standards. Clocks use elapsed UTC time from incident creation and do not pause while waiting. Reading an SLA endpoint or performing a workflow mutation materializes overdue milestones durably.

To run in the background:

```sh
docker compose up --build -d
```

View service status and logs:

```sh
docker compose ps
docker compose logs -f
docker compose logs -f backend
```

## Run checks

Run frontend unit tests and production build:

```sh
docker compose exec frontend npm test
docker compose exec frontend npm run build
```

Run backend system check and tests:

```sh
docker compose exec backend python manage.py check
docker compose exec backend python manage.py test
```

The backend test suite includes authentication/CSRF, role and visibility permissions, incident workflow/audit history, SLA calculations and history, and database-backed health checks. It uses the PostgreSQL test database in the Compose/CI workflow.

The backend test checks the health endpoint against a database-backed Django test database. These commands require the Compose services to be running.

## Stop the application

Stop and remove only this Compose project’s containers and network:

```sh
docker compose down
```

The named PostgreSQL volume remains, so database state persists after shutdown. To start again, run `docker compose up`. Do not use volume-removal flags unless intentionally discarding this project's local database.

## Development layout

- `frontend/` — React + Vite app and frontend test scaffold
- `backend/` — Django project, Django REST Framework configuration, and DB-aware health endpoint
- `compose.yaml` — project-scoped services and persistent PostgreSQL storage
- `.env.example` — non-secret local configuration example
- `.github/workflows/checks.yml` — frontend and PostgreSQL-backed backend CI checks

See `AGENTS.md` and `docs/` for approved scope, architecture, security, and future implementation requirements.
