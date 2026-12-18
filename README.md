# OpsDesk

OpsDesk is a planned internal IT incident management platform. This repository currently contains the Milestone 1 reproducible development foundation only; incident management, application authentication, SLA behavior, dashboards, and WebSockets are not implemented in this milestone.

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

Incident creation accepts title, description, category, and optional affected service. Reporter identity is derived from the session; priority and status use server defaults. This milestone does not implement assignment or status changes.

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

The backend test suite includes authentication/CSRF and incident API permission tests. It uses the PostgreSQL test database in the Compose/CI workflow.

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
