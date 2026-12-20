# OpsDesk — Codex Evidence Pack

## Purpose

This evidence pack documents the development of OpsDesk and the use of
Codex during planning, implementation, verification, and release preparation.

The challenge page specifies eight lifecycle stages, from Understand to
Automate, but does not publish the names of the six intermediate stages.
The labels below are descriptive working labels used to organise the
available evidence. They are not represented as official organiser labels.

## Lifecycle evidence map

| Stage | Working label | Project evidence | Current evidence status |
|---|---|---|---|
| 1 | Understand | `../problem-statement.md` | Problem, users, motivation, assumptions, and validation gaps documented. |
| 2 | Define | `../requirements.md` | MVP scope, user stories, acceptance criteria, permission matrix, and testing requirements documented. |
| 3 | Plan | `../roadmap.md`, initial planning commit | Milestones, timebox, exit evidence, and deferred scope documented. |
| 4 | Design | `../architecture-proposal.md`, `../../AGENTS.md` | Architecture, data model, security boundaries, workflow, and Codex working rules documented. |
| 5 | Build | `milestone-1.md`, `milestone-2a.md`, `milestone-2b.md`, `milestone-3a.md`, `milestone-3b.md`, `phase-4-user-management.md`, `production-configuration.md` | Implementation and production configuration hardening are recorded across the foundation, incident lifecycle, dashboard, and user-management work. |
| 6 | Verify and review | Milestone evidence documents, `phase-4-user-management.md`, `production-configuration.md` | Local Docker Compose startup and health verification are established. Final PostgreSQL backend suite: 81/81 passed; frontend suite: 39/39 passed; production build, Django system check, and migration consistency check passed. Hosted GitHub Actions success is not established. |
| 7 | Release | `../../README.md`, `../../compose.yaml` | Local Docker Compose startup and health verification are established. Public repository publication and public deployment remain pending; no public deployment is claimed. |
| 8 | Automate | `../../.github/workflows/checks.yml` | GitHub Actions frontend and PostgreSQL-backed backend jobs are configured. A successful hosted workflow run has not yet been established. |

## Codex model and usage evidence

See [`codex-usage.md`](codex-usage.md).

The model and reasoning-effort inventory is based on selected local
Codex rollout metadata from 16–19 December 2026. It preserves recorded
identifiers and reports attribution limitations. It is not a complete
conversation export and does not prove that every matching session
modified the Git repository.

## Codex task history

- [`codex-tasks.md`](codex-tasks.md) — summarised Codex task history from selected session excerpts.

## Milestone evidence

- [`milestone-1.md`](milestone-1.md) — development foundation.
- [`milestone-2a.md`](milestone-2a.md) — initial application and authentication work.
- [`milestone-2b.md`](milestone-2b.md) — incident workflow and assignment.
- [`milestone-3a.md`](milestone-3a.md) — SLA tracking.
- [`milestone-3b.md`](milestone-3b.md) — Team Lead dashboard.
- [`phase-4-user-management.md`](phase-4-user-management.md) — administrator user management and public comments.
- [`production-configuration.md`](production-configuration.md) — production secret/password validation and final configuration verification.

## Evidence integrity and limitations

- Test results are attributed to the milestone or verification period in
  which they were actually recorded.
- A configured CI workflow is not treated as a successful CI run.
- Local test results are not presented as production verification.
- The application is a demonstration-quality, single-organisation MVP,
  not a production-ready ITSM service.
- Customer adoption, time savings, and operational impact have not been
  measured.
- No raw Codex rollout files, authentication data, private prompts, or
  personal session data are included in this repository.
- Missing prompt details, model metadata, or verification results are
  not inferred.

## Remaining submission work

1. Review and strengthen the Codex task/prompt evidence using available
   source records without inventing historical interactions.
2. Run and verify the GitHub Actions workflow after repository publication.
3. Verify the documented application startup and demo workflow from a
   clean environment where practical.
4. Prepare a public repository and runnable release, subject to approval.
5. Review the final evidence pack for completeness and sensitive data.
