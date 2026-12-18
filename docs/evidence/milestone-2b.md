# Milestone 2B Evidence — Incident Workflow and Assignment

## Delivered workflow

The backend supports incident status, priority, and responder-assignment changes through authenticated Django REST Framework endpoints. Mutations are authorized on the server, stored with activity history, and reject invalid values or status transitions.

The complete approved status graph is:

1. `New → Triaged`
2. `Triaged → In Progress`
3. `In Progress → Waiting`
4. `Waiting → In Progress`
5. `In Progress → Resolved`
6. `Waiting → Resolved`
7. `Resolved → Closed`
8. `Resolved → In Progress` (reopen)
9. `Closed → In Progress` (reopen)

Every other status change is rejected without mutating the incident or adding an activity event. A no-op update returns the current incident without adding an event.

## Authorization and visibility

- Responder, Team Lead, and Administrator roles may change status, priority, and assignment.
- Employee/Reporter users cannot perform management changes.
- Employees can list and retrieve only incidents they reported, including their activity history. Responders and Team Leads can see the single team's incidents; Administrators can see incidents across the initial organisation.
- Assignment accepts only active users with the `RESPONDER` role. `null` is accepted to unassign. Employee, inactive, and nonexistent user IDs are rejected.
- Activity events use the authenticated request user as actor; actor identity is not accepted from client input.

## Activity history and transaction behavior

Status, priority, and assignment changes append an event with the incident, authenticated actor, action, old/new values, and creation timestamp. The service locks the incident row, applies the mutation, and creates the corresponding event inside one database transaction. If event creation fails, the incident mutation rolls back. No-op requests create no events.

Activity history is exposed as a read-only API. The event serializer marks all fields read-only, and the activity endpoint does not accept write methods. Instance-level event updates/deletes are rejected by the model. The incident foreign key uses `on_delete=PROTECT`, so an incident with activity events cannot be deleted through Django's ORM collector; the existing history remains intact. Migration `0002_activityevent` creates the event model; migration `0003_alter_activityevent_incident` changes the foreign-key deletion rule without rewriting the earlier migration.

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST`, `GET` | `/api/incidents/` | Create an incident; list incidents visible to the authenticated user |
| `GET` | `/api/incidents/{id}/` | Retrieve a visible incident |
| `PATCH` | `/api/incidents/{id}/status/` | Change status using `{"status": "..."}` |
| `PATCH` | `/api/incidents/{id}/priority/` | Change priority using `{"priority": "..."}` |
| `PATCH` | `/api/incidents/{id}/assignment/` | Assign/unassign using `{"assigned_responder": <user_id-or-null>}` |
| `GET` | `/api/incidents/{id}/activity/` | Read visible incident activity history |

Session authentication and CSRF protections from M2A apply to these endpoints.

## Verification evidence

### Codex-side checks

Codex could not connect to the configured PostgreSQL service and did not run Docker.

- `python manage.py check` — passed; no system-check issues.
- `python manage.py makemigrations incidents` — generated `0003_alter_activityevent_incident`. Django warned that it could not check migration-history consistency because the configured PostgreSQL connection timed out.
- `python manage.py makemigrations --check --dry-run` — no model changes detected; the same PostgreSQL migration-history connection warning appeared.

The incident test module was run using an in-memory SQLite database: **28/28 passed**. This run applied the migrations, including `0003`, and created/destroyed the SQLite test database. It covered normal creation, workflow mutations, history retrieval, rollback, and the `PROTECT` deletion regression. This is SQLite application verification, not PostgreSQL integration verification.

Source review confirmed `select_for_update()` is used inside the atomic mutation service. No concurrent-request test was run; locking behavior was not stress-tested.

### Developer-run WSL Docker Compose verification — PostgreSQL

The developer reported these results on **2026-12-18** for the PostgreSQL-backed Compose setup:

- All three Compose services became healthy.
- `python manage.py check` — passed.
- `showmigrations` showed accounts `0001` and incidents `0001`, `0002`, and `0003` applied.
- `python manage.py test` — **29/29 passed** against PostgreSQL; the test database was created and destroyed successfully.

These are developer-reported WSL results, separate from Codex's SQLite checks. Codex did not independently run or observe the WSL commands.

## Review status and limitations

- The nine status transitions above match the approved requirements; tests cover every old/new status pair, including rejected transitions and no-ops.
- Tests cover management-role access, employee denials and visibility, assignment eligibility, actor attribution, read-only activity access, event immutability, rollback on event failure, and protected incident deletion.
- No concurrency tests were run. Locking was reviewed in source only.
- CI and production verification were not performed or claimed.
- SLA calculations, dashboard, frontend incident UI, WebSockets, troubleshooting recommendations, integrations, and public comments are outside this M2B implementation scope.
