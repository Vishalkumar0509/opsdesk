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

## Production configuration requirements

`.env.example` and the fallback secret/database password are for local development only. When `DJANGO_DEBUG=0`, Django startup requires:

- An explicitly set `DJANGO_SECRET_KEY`, at least 50 characters long and containing at least 16 distinct characters. Generate it randomly with Django's `get_random_secret_key()` and provide it through deployment secret management; never use the local example value.
- An explicitly set, non-empty `POSTGRES_PASSWORD`; the local fallback password is not accepted in production mode.

With `DJANGO_DEBUG=0`, both session and CSRF cookies have `Secure` enabled. Production uses HTTPS on Render with Neon PostgreSQL. Deployment configures exact `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` values through the service environment.

## Public deployment

- Live application: <https://opsdesk-l5tc.onrender.com/>
- Database-aware health endpoint: <https://opsdesk-l5tc.onrender.com/api/health/>
- Public source repository: <https://github.com/Vishalkumar0509/opsdesk>

The production frontend build and Django checks passed, and the health endpoint was verified with an `ok` application and database response. These production checks are separate from the local test suites and hosted GitHub Actions runs. The documented hosted CI evidence includes five successful runs; see [`docs/evidence/README.md`](docs/evidence/README.md).

## Production image build (not a deployment)

The production configuration is separate from `compose.yaml`; the local development commands above remain unchanged. It builds Django with Gunicorn and builds the React assets into an Nginx image. Nginx serves the app and proxies `/api/` and `/admin/` on the same origin. PostgreSQL is external and must already be available; the production Compose file does not start a database.

Provide these values in the shell or deployment secret manager before building or starting production services. Do not create or commit a production `.env` containing credentials:

- `DJANGO_SECRET_KEY`: explicit random key, at least 50 characters and at least 16 distinct characters.
- `DJANGO_ALLOWED_HOSTS`: comma-separated exact DNS hostnames.
- `CSRF_TRUSTED_ORIGINS`: comma-separated HTTPS origins, for example `https://opsdesk.example.test`.
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and `POSTGRES_PORT`: credentials and connection details for the external PostgreSQL service. The local fallback password is rejected.
- Optional `DJANGO_SECURE_HSTS_SECONDS`, `GUNICORN_WORKERS`, `OPSDESK_WEB_PORT`, and `OPSDESK_SLA_TARGETS`.

The production web container binds to loopback by default on port 8080. Place it behind a trusted HTTPS-terminating ingress that is the only route to that listener and overwrites `X-Forwarded-Proto` with `https`. Django trusts that header for HTTPS detection and redirects HTTP requests. This configuration does not provide TLS certificates, an ingress, a database, hosting resources, or a deployment. Do not expose the loopback listener directly to untrusted networks.

After setting the required environment values, the production images can be built and the schema migrated with:

```sh
docker compose -f compose.production.yaml build
docker compose -f compose.production.yaml run --rm backend python manage.py migrate --noinput
docker compose -f compose.production.yaml up -d
```

These commands build and start only the separate production configuration; they have not been run as part of this configuration change. `compose.yaml` remains the local development workflow.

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
- `GET /api/incidents/{id}/comments/` — list public comments for an incident visible to the current user
- `POST /api/incidents/{id}/comments/` — add a public comment using JSON `{ "body": "…" }`; requires the CSRF token header
- `GET /api/incidents/{id}/activity/` — retrieve visible, read-only activity history
- `GET /api/incidents/{id}/sla/` — retrieve visible SLA deadlines, states, and target history
- `GET /api/dashboard/` — retrieve role-scoped incident and SLA metrics, responder workload where authorized, and the 10 newest visible activity events
- `GET /api/users/` — Administrator-only list of user profile, role, and active-status fields
- `POST /api/users/` — Administrator-only user creation with username, password, role, and optional profile fields
- `PATCH /api/users/{id}/` — Administrator-only role, active-status, or profile update
- `POST /api/users/{id}/password/` — Administrator-only password reset

The dashboard follows incident visibility: Employees see only their own incident metrics and activity; Responders and Team Leads see the single team's incidents; Administrators see the initial organisation's incidents. Employee responses and UI omit responder workload. Open incidents are New, Triaged, In Progress, or Waiting; Resolved and Closed are excluded. At-risk and breached SLA totals count response and resolution milestones separately, so one incident can contribute two milestones.

User management is available only to Administrator-role accounts. The API returns profile fields, role, and active status but never password data. Administrators can create users, update roles/profile fields and active status, and reset passwords. The API prevents self-deactivation and prevents deactivation or demotion of the last active Administrator. User administration uses the existing session authentication and CSRF protection; it does not create a separate authentication path.

Incident comments are public to every authenticated user who can view that incident; Employees can read and add comments on their own incidents. Comment bodies cannot be blank, and the API sets the author and timestamp from the authenticated request/server.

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

The backend test suite includes authentication/CSRF, role and visibility permissions, incident workflow/audit history, public comments, Administrator user management, SLA calculations and history, and database-backed health checks. It uses the PostgreSQL test database in the Compose/CI workflow.

The backend test checks the health endpoint against a database-backed Django test database. These commands require the Compose services to be running.

Recorded submission evidence distinguishes the environments: the local SQLite backend suite passed 88 tests; an earlier PostgreSQL-backed backend suite passed 81; and the frontend suite passed 39. The production frontend build and Django checks succeeded. Five successful hosted GitHub Actions runs are recorded separately in [`docs/evidence/README.md`](docs/evidence/README.md), as is the production health check. These counts are historical evidence and are not results of running the commands in this README during this documentation update.

## Stop the application

Stop and remove only this Compose project’s containers and network:

```sh
docker compose down
```

The named PostgreSQL volume remains, so database state persists after shutdown. To start again, run `docker compose up`. Do not use volume-removal flags unless intentionally discarding this project's local database.

## Development layout

- `frontend/` — React + Vite application and frontend tests
- `backend/` — Django project, Django REST Framework configuration, and DB-aware health endpoint
- `compose.yaml` — project-scoped services and persistent PostgreSQL storage
- `.env.example` — non-secret local configuration example
- `.github/workflows/checks.yml` — frontend and PostgreSQL-backed backend CI checks

See `AGENTS.md` and `docs/` for approved scope, architecture, security, and future implementation requirements.
