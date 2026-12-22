# Phase 4 — Administrator User Management Evidence

## Scope

Added Administrator-only user listing, creation, profile/role/active-status updates, and password reset. The feature uses the existing Django user model, session authentication, CSRF protection, React application shell, and same-origin API requests. User management itself required no schema changes. The public incident-comments feature introduced the IncidentComment data model and its migration, and extended ActivityEvent to record comment additions.

## Implemented behavior

- `GET /api/users/` lists username, role, active status, and basic profile fields. Passwords, hashes, staff flags, and superuser flags are not returned.
- `POST /api/users/` creates an account with a Django-hashed password and one of the four approved roles. Duplicate usernames and invalid/missing roles return validation errors.
- `PATCH /api/users/{id}/` updates role, active status, or profile fields.
- `POST /api/users/{id}/password/` resets a password through Django's password-setting API; no password is returned.
- `GET /api/incidents/{id}/comments/` lists public comments for incidents visible to the authenticated user; `POST` to the same path adds a public comment.
- Every user-management endpoint checks the authenticated user's Administrator role on the backend. The frontend displays Users navigation only to Administrators and still treats the API as the security boundary.
- Comment endpoints follow incident visibility, not the user-management Administrator restriction.
- The backend rejects self-deactivation and rejects deactivation/demotion of the last active Administrator. The active administrator set is row-locked while applying that invariant.
- Creation and reset call Django's password validation framework. The project now configures Django's standard attribute-similarity, minimum-length, common-password, and numeric-password validators.
- User-management actions are not appended to incident `ActivityEvent` records because those events require an incident and represent incident history. A separate cross-user audit log is not part of this slice.

## Verification performed in Codex

Backend commands ran from `backend/` using the repository virtual environment. Django checks ran normally; tests and migration checks used an in-memory SQLite database by loading the project settings with only `DATABASES` overridden in a temporary in-process settings module. Docker/PostgreSQL was not used in Codex.

- `.venv\Scripts\python.exe manage.py check` — passed; no issues.
- `.venv\Scripts\python.exe -c "import os,sys,types; import config.settings as base; module=types.ModuleType('config.sqlite_test_settings'); module.__dict__.update(base.__dict__); module.DATABASES={'default': {'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}}; sys.modules[module.__name__]=module; os.environ['DJANGO_SETTINGS_MODULE']=module.__name__; from django.core.management import execute_from_command_line; execute_from_command_line(['manage.py','makemigrations','--check','--dry-run'])"` — passed; no changes detected.
- The same command with `['manage.py','test']` as the final call arguments — **76 tests passed**, including a session-authenticated CSRF rejection/acceptance test for user creation.
- `.venv\Scripts\python.exe -m compileall -q accounts config incidents health` — passed.
- `npm test` from `frontend/` — **39 tests passed across 2 test files**.
- `npm run build` from `frontend/` — passed; Vite production build completed.
- `git diff --check` — passed. Git emitted its usual LF-to-CRLF working-copy warnings for repository files.

## Subsequent Docker and Browser Verification

The following later verification was supplied from the developer's WSL Docker and browser run. It is separate from the SQLite checks above.

### Docker-backed checks

- Full PostgreSQL-backed backend suite — **76/76 passed**.
- Account-specific backend suite — **12/12 passed**.
- Django system check — passed.
- Migration consistency check — passed.
- Frontend suite — **39/39 passed**.
- Vite production build — passed.

### Browser checks

- Administrator user listing and creation — verified.
- Role update — verified.
- Deactivation and reactivation — verified.
- Password reset — verified.
- Employee Users navigation hidden — verified.
- Employee direct `GET /api/users/` — HTTP 403 with `Only Administrators may manage users.`
- Self-deactivation and last-active-Administrator protections — covered by passing backend tests.

## Final verification update — 20 December 2026

The PostgreSQL result below was recorded after production-configuration hardening and applies to the later complete backend suite. It does not replace or retroactively change the historical Phase 4 result of 76/76 above.

- Full PostgreSQL-backed backend suite — **81/81 passed**.
- Django system check — passed.
- `makemigrations --check --dry-run` — reported no changes.

The five production-configuration tests and their separate verification are documented in [`production-configuration.md`](production-configuration.md).

## Later CI and production evidence update

Later recorded results include a local in-memory SQLite backend suite with
88 tests passed. The earlier PostgreSQL-backed backend suite remains 81/81;
it is a separate, earlier result and is not a PostgreSQL run of the 88-test
suite. The frontend suite remains 39/39 passed, with a successful production
frontend build and Django checks recorded separately. Five successful hosted
GitHub Actions runs have since been verified; their run IDs are indexed in
[`README.md`](README.md). Production uses Render and Neon, with the public
health endpoint verified as documented in
[`production-configuration.md`](production-configuration.md).

## Limitations

- Codex verification above used SQLite; the separate WSL run verified the listed PostgreSQL-backed behavior.
- The Phase 4 checks above are local and historical; later hosted CI and
  production evidence is documented separately.
- User-management changes are not written to a dedicated cross-user audit log; incident history remains unchanged.
- The password-reset endpoint uses Django's standard configured validators; no custom password-policy system was added.
- No concurrency stress test was performed, including for active-administrator locking.
