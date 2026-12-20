# Milestone 1 — Development Foundation

## Milestone reference

- Foundation commit: `4a19a7a`
- Commit date: 17 December 2026
- Planning commit: `4c371c2`
- Scope: establish the initial runnable application structure and development checks.

## Work delivered

The foundation commit introduced 29 files covering:

- React 19 and Vite frontend scaffold.
- Django backend and database-aware health endpoint.
- Dockerfiles for frontend and backend.
- Docker Compose configuration.
- Example environment configuration and Git ignore rules.
- README development and test instructions.
- GitHub Actions workflow for frontend and PostgreSQL-backed backend checks.

The preceding planning commit established `AGENTS.md` and the problem statement, requirements, architecture proposal, and roadmap.

## Initial test coverage

The original backend test in `backend/health/tests.py` checked that
`GET /api/health/` returned HTTP 200 and the JSON response:

`{"status": "ok", "database": "ok"}`

The original frontend test in `frontend/src/App.test.jsx` checked that
the starter application rendered its welcome heading and a backend
health link pointing to `/api/health/`.

The original frontend package scripts provided:

- `npm test` — run Vitest.
- `npm run build` — create the Vite production build.

The README also documented:

- `python manage.py check`
- `python manage.py test`

## CI configuration

`.github/workflows/checks.yml` defined separate frontend and backend jobs.

The frontend job installs dependencies, runs tests, and builds the app.
The backend job provisions PostgreSQL, installs Python dependencies,
runs Django's system check, and runs the backend test suite.

This records CI configuration only. A successful GitHub Actions run
for this milestone has not been established by the available evidence.

## Evidence limitations

The Git commit proves that the foundation files and initial tests were
added. It does not independently establish that the tests or production
build were executed successfully at the time of the milestone.

Later test results belong to their respective later milestones and
should not be retroactively attributed to Milestone 1.
