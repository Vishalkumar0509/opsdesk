# Milestone 3A Evidence — SLA Tracking Engine

## Scope and decisions

Milestone 3A adds server-side response and resolution SLA tracking to the incident workflow. Targets are centrally configured by `OPSDESK_SLA_TARGETS` in Django settings and can be supplied as JSON through the environment. The built-in demonstration defaults are:

| Priority | Response | Resolution |
| --- | ---: | ---: |
| Critical | 15 minutes | 4 hours |
| High | 1 hour | 8 hours |
| Medium | 4 hours | 24 hours |
| Low | 8 hours | 72 hours |

These are configurable MVP demonstration defaults, not industry standards. The clocks use elapsed calendar time in UTC, begin at the original `Incident.created_at`, and do not pause while an incident is Waiting.

Each incident has one response and one resolution `SlaMilestone`, enforced by a unique database constraint on incident and milestone kind. Milestones retain their target duration, deadline, state, breach time, and first completion time. `SlaTargetRevision` records initial targets and every priority-change snapshot with actor and timestamp. Completed and breached target snapshots are preserved; a later completion can add its first actual completion timestamp to a previously breached milestone without changing its breach state.

Response completes only on the first authorized `New → Triaged` transition. Resolution completes on first entry into `Resolved`. Reopening does not reset either milestone. For pending milestones, `PENDING` maps to the requirements' on-track display, `AT_RISK` begins within `max(20% of target duration, 15 minutes)` of the deadline, and a deadline strictly earlier than the current time is durably marked `BREACHED`. Completion at the deadline is treated as met.

There is no scheduler in the current stack. As approved for this MVP, overdue milestones are materialized idempotently on SLA GETs and workflow mutations under the incident row lock. The GET endpoint has no client write method, though the server may persist a newly overdue state while serving it.

## API

`GET /api/incidents/{id}/sla/` returns the current priority, response and resolution target seconds/deadlines/states, completion and breach timestamps, and ordered initial/priority-change target history. It uses the existing incident visibility scope: Employees can read only their own SLA details; authorized staff can read visible team/organisation incidents. The endpoint exposes no write operation.

Example response shape (timestamps and IDs are illustrative):

```json
{
  "incident": 42,
  "reference": "OPS-9A2C4E7D1B30",
  "priority": "MEDIUM",
  "response": {
    "target_seconds": 14400,
    "deadline": "2026-01-15T16:00:00Z",
    "state": "PENDING",
    "completed_at": null,
    "breached_at": null
  },
  "resolution": {
    "target_seconds": 86400,
    "deadline": "2026-01-16T12:00:00Z",
    "state": "PENDING",
    "completed_at": null,
    "breached_at": null
  },
  "history": [
    {
      "id": 15,
      "kind": "INITIAL",
      "actor": "mira.employee",
      "old_priority": null,
      "new_priority": "MEDIUM",
      "old_targets": null,
      "new_targets": {
        "response": {"target_seconds": 14400, "deadline": "2026-01-15T16:00:00+00:00"},
        "resolution": {"target_seconds": 86400, "deadline": "2026-01-16T12:00:00+00:00"}
      },
      "created_at": "2026-01-15T12:00:00Z"
    }
  ]
}
```

Priority changes retain the existing `PRIORITY_CHANGED` activity event and add an `SLA_TARGET_REVISED` event with old/new target snapshots. Incident changes, activity events, milestone updates, and target revisions are persisted in the existing atomic, row-locked workflow transaction. A unique milestone constraint prevents duplicate response/resolution rows.

## Migration

Migration `0004_alter_activityevent_action_slatargetrevision_and_more` adds the SLA target-revision and milestone tables, extends activity-event choices with `SLA_TARGET_REVISED`, adds the per-incident/per-milestone uniqueness constraint, and backfills existing incidents using the configured target mapping active when the migration runs. The backfill derives the initial priority and first response/resolution completion from existing activity events where available, applies historical priority changes to still-pending deadlines, and materializes deadlines already past. Migrations `0001`–`0003` were not edited.

## Tests and verification

### Codex-side verification — SQLite

- `python manage.py check` — passed; no system-check issues.
- `python manage.py makemigrations --check --dry-run` — no model changes detected. Django warned that it could not check migration-history consistency because the configured PostgreSQL service was unreachable from Codex.
- Full Django test suite using an in-memory SQLite database — **45/45 passed**; test database created and destroyed successfully. Coverage includes all four target configurations, UTC/original-created-time deadlines, at-risk and deadline boundaries, met/breached response and resolution, priority revisions before and after outcomes, immediate breach after a target reduction, reopen behavior, Waiting clock behavior, visibility, read-only access, rollback, uniqueness, and idempotent breach persistence through repeated authenticated SLA endpoint GETs.
- A separate SQLite migration-backfill exercise passed: an existing incident with a recorded response and priority change migrated to a `MET` response, a `BREACHED` resolution, and two target revisions.
- Codex did not run Docker or verify PostgreSQL. SQLite results do not establish PostgreSQL behavior.

### WSL Docker Compose verification — PostgreSQL

- `docker compose up --build -d --wait` — completed successfully.
- `docker compose ps` — backend, frontend, and PostgreSQL containers reported healthy.
- `docker compose exec backend python manage.py check` — passed; no system-check issues.
- `docker compose exec backend python manage.py showmigrations accounts incidents` — all migrations applied, including `incidents.0004_alter_activityevent_action_slatargetrevision_and_more`.
- `docker compose exec backend python manage.py migrate` — no migrations to apply.
- `docker compose exec backend python manage.py test` — found **45 tests; all 45 passed** against the Compose PostgreSQL-backed configuration. Test database created and destroyed successfully.

The SQLite results above are Codex-side checks; the commands and results in this section are the developer's WSL PostgreSQL-backed verification. CI and production verification were not performed or claimed. No concurrent-request test was run; row-locking and uniqueness protections were reviewed in source but not tested with concurrent requests.

## Limitations

- No scheduler exists. A breach becomes durable on the first SLA read or workflow mutation after its deadline, rather than at the exact instant without traffic.
- Dashboard, frontend SLA presentation, WebSockets, Redis, AI, and integrations remain out of scope.
- No production SLA policy or business-hours calendar is defined; the shipped durations are demonstration defaults only.
