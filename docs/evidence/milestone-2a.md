# Milestone 2A Evidence

## Scope decisions

- Added `accounts.User` as the Django custom user model using `AbstractUser` before creating any user-related migration. Django remains responsible for password storage and session authentication.
- API permissions scope Employee/Reporter reads to their own incidents; Responder, Team Lead, and Administrator reads cover the single initial organisation/team. All valid roles may create incidents, with reporter derived from the authenticated session.
- Incident references use an `OPS-` prefix, a generated suffix, and a database unique constraint; insertion retries when a generated reference collides.
- Session authentication uses Django's standard session cookie. CSRF is explicitly enforced on login/logout and by DRF SessionAuthentication for authenticated unsafe API requests.
- Authorization hardening accepts only the four approved roles (`EMPLOYEE`, `RESPONDER`, `TEAM_LEAD`, `ADMINISTRATOR`) on incident endpoints. An invalid-role regression test denies list, create, and detail access.
- This milestone adds no status transitions, assignment changes, SLA behavior, frontend incident UI, WebSockets, or integrations.

## Commands and actual results

### Codex-side checks

- `python manage.py check` — passed; no system-check issues.
- `python manage.py makemigrations accounts incidents --noinput` — generated the two initial migrations. Django warned that it could not verify migration history because the local PostgreSQL connection at `127.0.0.1:5432` rejected the configured password; migration files were generated successfully.
- `python manage.py makemigrations --check --dry-run --skip-checks` — reported no model changes. The same local migration-history connection warning appeared.
- Initial backend suite using an in-memory SQLite test database — passed: 16 tests. After authorization hardening, the Codex-side SQLite suite passed 17/17 tests. These SQLite runs exercise application behavior but do not verify PostgreSQL integration.
- Docker Engine was inaccessible to Codex, so Codex did not run Compose or PostgreSQL-backed tests.

### Developer-reported WSL Docker Compose verification

The developer ran `docker compose up --build -d --wait`; all three services became healthy. In the backend container:

- `python manage.py check` — passed.
- `python manage.py showmigrations accounts incidents` — both `0001_initial` migrations were applied.
- `python manage.py test` — 17 tests passed against the PostgreSQL-backed Compose configuration. The test database was created and destroyed successfully. The invalid-role list/create/detail regression test is included in this 17/17 result.

The developer reported running `docker compose down` afterward; the OpsDesk containers and network were removed and the named database volume was retained. No CloudForge resources were accessed or changed.

### Developer-reported HTTP smoke tests

- `GET /api/health/` — HTTP 200; database reported OK.
- Unauthenticated `GET /api/auth/me/` — HTTP 401.
- Unauthenticated `GET /api/incidents/` — HTTP 401.
- `GET /api/auth/csrf/` — HTTP 200; CSRF cookie and token issued.
- Login `POST` without a CSRF header — HTTP 403; CSRF token missing.

## Remaining scope limitations

- No status transitions, assignment changes, SLA behavior, frontend incident UI, WebSockets, or integrations are implemented in this milestone.
- No production deployment or production security certification has been completed.
- No CloudForge resources were accessed or changed.
- CI was not reported as run; no CI result is claimed here.
