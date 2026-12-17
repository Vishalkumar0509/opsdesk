# OpsDesk: Product Requirements

**Status:** Approved MVP decisions for planning
**Audience:** Employees, IT support/DevOps responders, team leads, administrators
**Timebox:** One solo developer, approximately 80–100 focused hours over four weeks

## Product goal and boundary

Provide one dependable place for a single internal IT team to report and manage incidents, with clear ownership, predictable status, visible elapsed-time SLA targets, public comments, activity history, and an operational dashboard. This MVP is a demo-quality single-organisation incident workflow, not a production-ready ITSM suite.

## MVP requirements

1. **Authentication and users:** Django session authentication for named users; an Administrator can create, deactivate, and assign one of the four roles. Manual provisioning only.
2. **Incident intake:** any authenticated role can create an incident with title, description, category, and optional affected service. Server assigns reference, reporter, UTC creation time, initial `New` status, and default `Medium` priority.
3. **Visibility:** Employees/Reporters see only incidents they reported. Responders and Team Leads see incidents in the single team. Administrators can view/manage incidents across the initial organisation. Apply scope on list, detail, comments, history, dashboard, and API actions.
4. **Priority:** exactly `Low`, `Medium`, `High`, `Critical`. Responders, Team Leads, and Administrators may change priority; every change records old/new priority and SLA target snapshots.
5. **Assignment:** Responders, Team Leads, and Administrators may assign/reassign an eligible active Responder in the single team. Employees cannot assign. Unassigned incidents remain visible to the team.
6. **Status workflow:** `New → Triaged → In Progress ↔ Waiting → Resolved → Closed`. Also allow `Resolved → In Progress` and `Closed → In Progress` as explicit reopen transitions. Only Responders, Team Leads, and Administrators can change status. All other transitions are rejected without state mutation.
7. **SLA tracking:** response and resolution clocks use elapsed calendar time in UTC, begin at incident creation, and do not pause. Response is acknowledged on the first transition from `New` to `Triaged` by an authorized staff role. Resolution is achieved on the first transition to `Resolved`. Display deadline and `on track`, `at risk`, `breached`, or `met` state. At-risk means the deadline is within the greater of 20% of the target duration or 15 minutes.
8. **Demonstration SLA defaults:** these are **configurable MVP demonstration defaults, not industry standards**. They are editable in the initial configuration and used by the seed/demo scenario.

   | Priority | Response target | Resolution target |
   | --- | ---: | ---: |
   | Critical | 15 minutes | 4 hours |
   | High | 1 hour | 8 hours |
   | Medium | 4 hours | 24 hours |
   | Low | 8 hours | 72 hours |

9. **Priority-change SLA policy:** do not reset the clock. While a milestone is pending, changing priority revises that milestone's deadline to `incident.created_at + new priority duration`; the new target can therefore already be breached at the moment of the change. Preserve every old/new target snapshot and the actor/time in activity history. If a milestone is already `met` or `breached`, its outcome and target snapshot are immutable; priority changes do not erase or reclassify it. If a pending target deadline has passed, record breach as a durable outcome. For resolution, the first `Resolved` time/outcome remains the initial resolution SLA result even if the incident is later reopened; later resolution cycles remain in status history but do not replace that initial result.
10. **Comments/history:** public comments only in the initial MVP; any user allowed to view an incident can read its comments and activity. Authors with incident visibility can comment. Internal-only notes are deferred unless all MVP criteria pass early. Append actor/time events for creation, assignment, priority, status, comments, SLA target revisions, and resolution/reopen.
11. **Dashboard:** authorized users see counts by status/priority, unassigned items, at-risk/breached SLA items, and a recent activity or volume view, all respecting their incident visibility scope.
12. **Usability/demo baseline:** validated fields, useful loading/error/empty states, keyboard-operable core flows, responsive desktop/mobile-width screens, and fictional seeded data.

## Permission matrix

Permissions apply to the API and UI. “Team” means the single initial internal IT team; every read/action also requires authentication.

| Action | Employee / Reporter | Responder | Team Lead | Administrator |
| --- | --- | --- | --- | --- |
| View incidents | Own reported incidents only | All team incidents | All team incidents | All incidents in initial organisation |
| Create incident | Yes | Yes | Yes | Yes |
| Assign/reassign responder | No | Yes, eligible active team responders | Yes, eligible active team responders | Yes, eligible active responders in organisation |
| Change priority | No | Yes, visible team incidents | Yes, visible team incidents | Yes, organisation incidents |
| Change status / reopen | No | Yes, visible team incidents | Yes, visible team incidents | Yes, organisation incidents |
| Add/read public comments | Own incidents | Visible team incidents | Visible team incidents | Organisation incidents |
| Read activity history | Own incidents | Visible team incidents | Visible team incidents | Organisation incidents |
| Manage users and roles | No | No | No | Yes: create, deactivate, set role |

Reporters may see the assigned responder's display name, status, public comments, activity, and SLA state for their own incidents. User management does not include SSO, bulk provisioning, or password-policy administration beyond Django's baseline.

## User stories and measurable acceptance criteria

| ID | User story | Acceptance criteria |
| --- | --- | --- |
| US-01 | As an employee, I want to report a problem and receive confirmation. | Valid form creates exactly one incident with unique reference, authenticated reporter, `New`, `Medium`, UTC timestamp, and visible confirmation. Missing/invalid required fields return field-level errors and create no incident. |
| US-02 | As a reporter, I want to follow my own incident. | Reporter can list/open own incident and see status, assignee display name, public comments, history, deadlines, and SLA state. Direct ID/list/filter attempts for another reporter's incident return 404/403 and reveal no record fields. |
| US-03 | As a responder, I want to claim and assign team work. | Responder can assign/reassign only eligible active team responders on team incidents; every assignment stores old/new user, actor, and timestamp. Employee assignment attempts fail without state/history changes. |
| US-04 | As staff, I want a consistent priority and status workflow. | Only the four defined priorities are accepted. Allowed transitions exactly match the published graph, including reopen to `In Progress`; invalid transitions fail with no mutation/event. Employees cannot change priority/status. |
| US-05 | As a lead, I want SLA progress that is explainable. | Demo defaults match the table; clocks use UTC elapsed time from creation, acknowledgement is first `New → Triaged`, resolution is first `Resolved`, and at-risk boundary follows the stated formula. Tests cover just before/at/after each deadline. |
| US-06 | As staff, I want priority changes to be auditable. | A priority change stores old/new priority and response/resolution target snapshots. Pending target is recalculated from original creation time. Previously met/breached results and their target snapshots remain unchanged. A lower new target can become immediately breached and is durably recorded. |
| US-07 | As a participant, I want to communicate and inspect the record. | Any user with visibility can read/add public comments. Creation, assignment, priority, status, comment, SLA revision, resolution, and reopen history entries include actor/time; state and event write atomically. |
| US-08 | As a lead/manager, I want an accurate dashboard. | Counts for status, priority, unassigned, at-risk, and breached match the permitted incident dataset and active filters; seeded demo totals reconcile with incident list. |
| US-09 (optional stretch) | As a responder, I want updates without manual refresh. | If WebSockets are implemented: in an authenticated second session, an authorized update appears within 3 seconds in at least 19/20 scripted runs; unauthorized subscription is rejected; reconnect fetches canonical API state. |

## Authentication, security, and operations

- **Chosen browser auth:** Django session authentication with a host-only, `HttpOnly`, `SameSite=Lax` session cookie. Enable `Secure` in HTTPS deployments. Use CSRF protection for unsafe requests; provide the CSRF token through Django's standard CSRF cookie/bootstrap flow and send it in the expected request header. The CSRF token need not be the session cookie.
- **Local development:** use a same-origin Vite development proxy for `/api` and Django auth/CSRF paths so browser cookies remain first-party. Local HTTP may use `SESSION_COOKIE_SECURE=False` and `CSRF_COOKIE_SECURE=False` only in explicit local settings; never reuse those settings for deployment. Set `CSRF_TRUSTED_ORIGINS` and allowed hosts for the actual local host/port. Avoid permissive credentialed CORS.
- **Deployment:** serve over HTTPS; set session and CSRF secure-cookie flags; configure trusted origins, allowed hosts, proxy SSL handling, secret key, and exact frontend/API origin. Keep secrets in environment/secret management, never source control. Verify login, CSRF rejection, logout, session expiry, and cookie flags.
- **Authorization:** enforce the matrix and object scope server-side for every list/detail/mutation/comment/history/dashboard endpoint. Hiding controls in React is not security. Test IDOR and role escalation attempts.
- **Input/output:** validate and length-limit text; render as escaped text to prevent stored XSS; use ORM queries; return safe errors; redact sensitive incident content and tokens from logs.
- **SLA/audit:** UTC storage, server-side calculations, transactional activity events, append-only SLA outcomes, restricted destructive actions. Define backup, retention, and recovery before a real-data pilot.
- **WebSockets:** optional only; same authentication and incident visibility checks as HTTP. Failure must not prevent core work; clients refetch canonical API state after reconnect.

## Testing strategy

1. Backend unit tests for permission matrix/object scope, allowed transition graph, priority validation, deadline formulas, at-risk boundary, priority-change snapshots, sticky met/breached outcomes, reopen behavior, and dashboard counts.
2. API tests for every role/action combination: own vs other reporter, team vs organisation scope, assignment eligibility, user management, comments/history, CSRF/session behavior, and invalid payloads.
3. Frontend tests for role-aware controls, form errors, filters, SLA labels, and loading/error/empty states.
4. End-to-end demo: Employee submits Critical incident → Responder acknowledges (`New → Triaged`), assigns owner, adds public comment and progresses status → priority changes, showing old/new SLA targets in history without erasing an outcome → resolves → Team Lead sees correct queue/dashboard → reporter sees own record only. Include a seeded case already SLA-breached to demonstrate dashboard totals.
5. Optional realtime tests only if WebSockets are added; do not make them a release criterion for the MVP.
6. CI/manual checks: frontend build, backend tests, basic dependency/advisory and secret review, and clean local startup with demo data. Record actual results and limitations.

## Future enhancements

Internal-only notes; WebSocket live updates; business-hour calendars; SLA escalation/notifications; email/chat intake; report export; problem records/postmortems; attachments; asset/service catalog; SSO/SCIM; multiple teams/tenants; on-call/monitoring integrations; mobile app; generative or AI recommendations. Troubleshooting recommendations are deferred beyond the MVP and require vetted content and user validation.
