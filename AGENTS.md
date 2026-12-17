# OpsDesk Agent Instructions

## Source of truth and project scope

- Read `docs/problem-statement.md`, `docs/requirements.md`, `docs/architecture-proposal.md`, and `docs/roadmap.md` before making product or architecture changes. Treat these four documents as the approved source of truth. Do not silently change approved requirements; identify conflicts or proposed changes and get them explicitly approved before implementation.
- Build only the single-organisation, single-team internal IT incident management MVP described in those documents.
- Use React + Vite, Django REST Framework, PostgreSQL, Django session authentication, and CSRF protection as specified. Keep local HTTP cookie settings isolated from deployment settings; deployment requires HTTPS and secure cookies.

## Authorization and incident workflow

- Enforce all four roles on the backend: Employee/Reporter, Responder, Team Lead, and Administrator. Implement the complete permission matrix in `docs/requirements.md`. Frontend visibility is for usability only and must never be treated as a security control.
- Enforce incident ownership and team/organisation visibility on every API endpoint, including list and detail queries, comments, activity history, dashboard aggregates, and optional WebSocket subscriptions. Test direct-object access and IDOR attempts.
- Implement only the approved status transitions in `docs/requirements.md`. Reject invalid transitions without changing incident state or adding misleading activity events.
- Implement UTC elapsed-time SLA calculations, the configurable MVP demonstration defaults, the at-risk boundary, priority-change target snapshots, and immutable completed/breached outcomes exactly as specified. Do not reset clocks or erase/reclassify recorded outcomes on a priority change or reopen.
- Persist each incident mutation and its corresponding activity event (and SLA outcome/revision where applicable) transactionally.
- Use public comments only. Do not implement internal notes, troubleshooting recommendations, AI diagnosis, or integrations in the MVP.
- WebSockets are optional. Implement them only after every core acceptance criterion passes; preserve a complete HTTP/API fallback and enforce the same access rules.

## Testing and implementation practice

- Write tests alongside implementation. Prioritize the role/permission matrix, object-level access and IDOR, allowed and rejected status transitions, SLA deadlines and boundaries, priority changes and immutable outcomes, transactional history, and dashboard scope.
- Never hardcode secrets, commit credentials, or use real incident/user data in development fixtures, prompts, screenshots, or demos. Use fictional data and environment-based secrets.
- Never claim that tests or checks passed unless they were actually run. Record the command/workflow, revision, result, and any failure or limitation.
- Prefer small, reviewable changes. Explain the purpose and acceptance criteria of each implementation milestone; avoid unrelated refactors and scope expansion.
- Update relevant documentation and the Codex Evidence Pack with actual decisions, commands, test results, reviews, milestones, and known limitations. Keep evidence factual and redact sensitive information.

## Change control

- Before implementation, check changes against the four planning documents and this file. If a requirement is ambiguous or appears inconsistent, report the exact conflict and ask for a decision rather than inventing a new product rule.
- Keep deferred features deferred. In particular, do not trade core permissions, SLA correctness, or test coverage for optional realtime or other stretch work.
