# OpsDesk: One-Month Roadmap and Evidence Plan

**Planning horizon:** Four weeks, solo developer
**Capacity assumption:** 80–100 focused hours total (about 20–25 hours/week), with roughly 15–20 hours reserved across the month for defects, integration, and demo rehearsal. If actual availability is lower, reduce dashboard polish and skip all stretch work; do not compress permission or SLA verification.

## Delivery boundary

The month aims for a reliable, demonstrable single-team incident workflow, not production deployment. Scope is fixed to four roles, scoped visibility, incident creation/assignment/status/priority, the specified configurable demo SLA defaults, public comments/history, and dashboard. Django session + CSRF behavior is part of core scope. WebSockets are optional. Troubleshooting recommendations are deferred beyond the MVP.

## Four-week plan

| Week | Focus and approximate effort | Exit evidence |
| --- | --- | --- |
| 1 — Confirm and design (12–16h) | Freeze workflow, role matrix, priority-change and SLA semantics; sketch the main screens; define user stories, API boundaries, data model, and local/deployment auth settings; choose fictional demo scenario. | Agreed scope and decision log; role/action matrix; transition graph; SLA examples including a priority change after a breach; acceptance/test checklist. |
| 2 — Vertical slice (24–28h) | Implement the smallest complete path: session login/CSRF, role and visibility checks, create/list/detail, assignment, priority/status actions, public comments and event history. Add tests alongside rules. | Employee submit → responder triage/assign/comment flow works; denied access is tested; all mutations create history. |
| 3 — SLA and overview (22–26h) | Implement target configuration/defaults, UTC deadlines/outcomes, sticky SLA results and priority revisions; dashboard; validation and error states; complete role matrix/API tests and lifecycle smoke. | SLA boundary and priority-change cases pass; dashboard reconciles to seeded incidents; all core acceptance criteria have recorded outcomes. **Gate:** no realtime work unless core is complete and tested. |
| 4 — Stabilize and demonstrate (16–20h) | Fix defects; clean local startup and fictional seed data; verify session/CSRF settings and safe text rendering; perform dependency/security review; rehearse judge demo and prepare fallback screenshots/recording; capture evidence and limitations. | Clean demo run; test/acceptance summary; no unresolved blocker; Codex Evidence Pack indexed. If spare time remains, consider one small WebSocket update path with tests. |

Effort ranges are a planning estimate, not a promise. If the developer has materially fewer than 80 focused hours, use a slimmer dashboard with counts and filters, avoid WebSockets entirely, and preserve the full security/workflow/SLA acceptance bar. No internal-only comments, recommendation engine, integrations, or production infrastructure are scheduled.

## Optional differentiator gate

WebSockets may be attempted only after all core acceptance criteria, including authorization and SLA cases, pass and at least 4–5 focused hours remain for a narrow implementation, permission/reconnect checks, and rehearsal. If not, omit them and demonstrate normal refresh. Troubleshooting recommendations remain deferred; a future experiment should use approved category checklists with source/owner and should not generate or execute remediation.

## Judge demonstration

Run a 4–6 minute scenario using two pre-authenticated browser sessions and fictional seeded records:

1. Employee creates a Critical VPN incident and receives a reference; show that an employee cannot inspect another reporter's incident.
2. Responder moves it `New → Triaged` (the acknowledgement event), assigns an eligible Responder, posts a public comment, and changes priority.
3. Show the activity entry with old/new priority and target deadlines. Use a seeded example whose SLA was already met or breached to demonstrate that the previous result remains visible after a priority change.
4. Progress through `In Progress` and `Resolved`; show first-resolution outcome and Team Lead dashboard totals for unassigned, at-risk, and breached incidents.
5. Show Reporter visibility of their own public record. If optional WebSockets are stable, show the second session update; otherwise refresh.

Explain the elapsed-time demonstration policy, server-side role checks, test evidence, and limitations. Keep a fallback seeded state and screenshots/short recording; do not use real user or incident data.

## Codex Evidence Pack

Once implementation starts, preserve a compact evidence index in a future `evidence/` directory (no evidence files are created by this plan):

| Evidence | Retain |
| --- | --- |
| Prompts/task briefs | Initial prompt, approved decisions, milestone prompts, material changes; redact secrets and personal data |
| Model usage | Model/version where available, date, task, accepted/changed/rejected outcome; do not imply generated output was verified |
| Decisions | Date, context, alternatives, decision, consequence, owner, unresolved follow-up; include permission, auth, SLA, and realtime gate |
| Reviews | Human architecture/security review notes, findings, fixes, remaining risks |
| Test results | Exact command or workflow, revision, date, pass/fail, failures and disposition; CI links/log excerpts |
| Milestones | Week-1 scope freeze, vertical slice, week-3 core gate, release/demo readiness |
| Demo artifacts | Fictional seed-data note, script, screenshots/recording, fallback and limitations |
| Research provenance | Source URLs, review date, vendor fact versus product assumption |

Link artifacts to requirement IDs. Exclude credentials, real incident content, and sensitive user information. Preserve actual command/CI output and review results; a plan or generated implementation is not proof of passing acceptance criteria.

## Assumptions and unresolved items

- Capacity estimate assumes 20–25 focused hours each week; revise scope if availability differs.
- Local Compose remains the reproducible development baseline. The submitted public deployment is hosted on Render with Neon PostgreSQL; this does not establish a production pilot or operational readiness for real incident data.
- Demo SLA defaults and at-risk formula are configurable examples, not contractual or industry standards. Validate before operational use.
- Real-data deployment would require backup/restore, monitoring, retention, HTTPS, and an operational owner beyond this month.
- User interviews may not be available; record that as a discovery limitation.
