# OpsDesk — Codex Evidence Pack

## Purpose

This evidence pack documents the development of OpsDesk and the use of
Codex during planning, implementation, verification, and release preparation.

The evidence is organised under the challenge's exact eight lifecycle
stages.

## Lifecycle evidence map

| Stage | Project evidence | Evidence status |
|---|---|---|
| 1. Understand | `../problem-statement.md` | Problem, users, motivation, assumptions, and validation gaps documented. |
| 2. Plan | `../requirements.md`, `../roadmap.md` | MVP scope, acceptance criteria, permission matrix, milestones, and deferred scope documented. |
| 3. Build | `../architecture-proposal.md`, milestone documents, `production-configuration.md` | Architecture and implementation across the incident workflow, dashboard, user management, and production configuration are recorded. |
| 4. Test | Milestone evidence documents; hosted runs listed below | Local SQLite backend suite: 88 passed. Earlier PostgreSQL-backed backend suite: 81 passed. Frontend suite: 39 passed. Production frontend build, Django checks, and production health check passed. Five hosted GitHub Actions runs are also verified. |
| 5. Review | Milestone evidence documents, `production-configuration.md` | Permission and workflow checks, configuration review, and known limitations are recorded. Full authenticated production behavior and performance/security certification were not verified. |
| 6. Document | This evidence pack, `codex-usage.md`, `codex-tasks.md`, milestone documents | Recorded project decisions, selected sanitized Codex metadata/task evidence, actual checks, and limitations are indexed. |
| 7. Ship | `../../README.md`, Render and Neon production configuration, [submission PDF](../OpsDesk_Evidence_Pack.pdf) | Public repository and live Render application backed by Neon. The application and database-aware health endpoint were observed healthy on 22 December 2026. |
| 8. Automate | `../../.github/workflows/checks.yml` | Five successful hosted GitHub Actions runs verified: [51020672814](https://github.com/Vishalkumar0509/opsdesk/actions/runs/51020672814), [50796170339](https://github.com/Vishalkumar0509/opsdesk/actions/runs/50796170339), [50794442877](https://github.com/Vishalkumar0509/opsdesk/actions/runs/50794442877), [50769995047](https://github.com/Vishalkumar0509/opsdesk/actions/runs/50769995047), and [50622027609](https://github.com/Vishalkumar0509/opsdesk/actions/runs/50622027609). |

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

- [`../OpsDesk_Evidence_Pack.pdf`](../OpsDesk_Evidence_Pack.pdf) — submission-ready visual summary; regenerate with [`../README-Evidence-Pack.md`](../README-Evidence-Pack.md).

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

## Deployment and verification links

- Public repository: <https://github.com/Vishalkumar0509/opsdesk>
- Live application: <https://opsdesk-l5tc.onrender.com/>
- Health endpoint: <https://opsdesk-l5tc.onrender.com/api/health/>
- Production hosting: Render application with Neon PostgreSQL.

The hosted CI results are separate from local test results and production
health verification. See the submission PDF for the concise reviewer view.
