# OpsDesk: Problem Statement and Product Discovery

**Status:** Planning proposal aligned to approved MVP decisions
**Product:** Smart IT Incident Management Platform
**Initial market:** Internal IT teams in small and medium-sized organisations

## Problem

Employees report technical problems through chat, email, hallway conversations, and direct messages. Without a dependable shared record, requests can be missed, ownership can be unclear, urgency can be judged inconsistently, and resolution context can disappear during handoffs. Leads and managers then struggle to see workload, overdue incidents, and service-target outcomes.

OpsDesk is planned as a focused system of record for one internal IT team. Employees report and follow their own issues; Responders and Team Leads manage incidents across their team; Administrators manage incidents and users across the initial organisation. The MVP emphasizes reliable creation, assignment, status, SLA tracking, public comments, history, and dashboard visibility.

## Real-world relevance

An unresolved IT issue can prevent an employee from working, interrupt a business process, or create operational risk. Even routine work consumes time when responders must reconstruct context or chase ownership. Consistent records and timestamps support coordination and learning. These are problem-level reasons for the product; OpsDesk has no measured impact yet, so claims of reduced resolution time or cost remain hypotheses.

Incident management is an established product category. Atlassian documents employee request intake, incident timelines, escalation, and problem management in Jira Service Management ([incident management](https://www.atlassian.com/software/jira/service-management/features/incident-management)); Freshservice describes incident handling with SLA management and reporting ([features](https://www.freshworks.com/freshservice/features/)); ServiceNow describes incident, change, problem, and request management together ([ITSM](https://www.servicenow.com/products/itsm.html)). PagerDuty describes response workflows and on-call escalation ([incident management](https://www.pagerduty.com/platform/incident-management/)). These are vendor descriptions, not independent evaluations. The reviewed pages establish available product capabilities, not market share, customer satisfaction, relative price, ease of setup, or a gap among small and medium organisations.

## Users and needs

| Persona | Need | MVP success |
| --- | --- | --- |
| Employee / Reporter | Report an issue and understand its progress | Create an incident, receive reference, see only own incidents and their public updates |
| Responder (IT Support or DevOps) | Queue, ownership, priority, context, and reliable handoff | View team incidents, assign an eligible responder, change priority/status, comment, and preserve history |
| Team Lead | Workload and SLA visibility | Manage team incidents and use dashboard to find unassigned, at-risk, or breached work |
| Administrator / IT Manager | Organisation-level oversight and user access | View/manage all incidents in the initial organisation and manage user accounts/roles |

## Differentiation opportunity: hypothesis, not verified fact

Existing products document broad ITSM capabilities and/or incident response capabilities, so OpsDesk should not claim that its proposed individual features are unique. A testable opportunity is a deliberately small internal-team workflow with transparent SLA clocks, auditable priority changes, and a straightforward permission model. The value hypothesis is low-friction use for a small team that wants incident control without first modeling a broader service-management operation. This ease-of-use or unmet-need claim is not verified by product pages.

WebSocket live updates are an optional demonstration differentiator only after core requirements pass. Troubleshooting recommendations are deferred beyond the MVP pending vetted content and user validation. Validate the opportunity with 5–8 target users: observe current intake/handoff, ask how they define SLA targets, identify access boundaries, and compare task completion/comprehension using the proposed workflow.

## Confirmed MVP decisions

- One organisation and one internal IT team; manual user provisioning.
- Roles: Employee/Reporter, Responder, Team Lead, Administrator. The requirements document contains the authoritative permission matrix.
- Employees can read only incidents they reported; Responders and Team Leads can read team incidents; Administrators can manage the initial organisation.
- Priorities: Low, Medium, High, Critical. Demonstration target defaults are Critical 15m/4h, High 1h/8h, Medium 4h/24h, Low 8h/72h (response/resolution). They are configurable MVP demo defaults, not industry standards.
- Public comments only; internal-only notes are deferred unless core functionality is complete early.
- Browser authentication uses Django sessions with HttpOnly cookies and CSRF protection; local and deployed cookie settings differ as specified in requirements and architecture.
- Priority changes preserve old/new target snapshots. Previously met or breached SLA outcomes are not erased or reclassified.
- Status transitions, SLA definitions, data model, permission enforcement, tests, and demonstration workflow are specified consistently in the other planning documents.

## Assumptions and remaining validation

The demonstration uses elapsed calendar-time clocks, a 20%/15-minute at-risk threshold, and first `New → Triaged` as acknowledgement. These choices make an MVP policy testable but need confirmation before any real service commitment. Business-hour calendars, email/chat intake, SSO, multi-team structures, production reliability, and recommendation quality are outside the initial scope. Customer demand and willingness to adopt remain unvalidated.
