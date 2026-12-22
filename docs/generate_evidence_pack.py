#!/usr/bin/env python3
"""Build the OpsDesk submission PDF with the installed Edge or Chrome browser."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


DOCS_DIR = Path(__file__).resolve().parent
ASSET_DIR = DOCS_DIR / "evidence" / "assets" / "screenshots"
OUTPUT_PDF = DOCS_DIR / "OpsDesk_Evidence_Pack.pdf"
SCREENSHOTS = {
    "signin": ASSET_DIR / "01-sign-in-registration.png",
    "dashboard": ASSET_DIR / "02-employee-dashboard.png",
    "incidents": ASSET_DIR / "03-employee-incidents.png",
    "admin_create": ASSET_DIR / "04-admin-create-user.png",
    "admin_list": ASSET_DIR / "05-admin-users-list.png",
}


def find_browser() -> Path:
    configured = os.environ.get("CHROME_BIN")
    candidates = [configured] if configured else []
    if os.name == "nt":
        candidates.extend(
            [
                str(Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"),
                str(Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Microsoft/Edge/Application/msedge.exe"),
                str(Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe"),
            ]
        )
    for command in ("msedge", "microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(command)
        if found:
            candidates.append(found)
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    raise RuntimeError("Install Microsoft Edge or Google Chrome, or set CHROME_BIN.")


def image(key: str, alt: str, extra_class: str = "") -> str:
    source = SCREENSHOTS[key].resolve().as_uri()
    return f'<img class="screenshot {extra_class}" src="{source}" alt="{alt}">'


def section_page(number: int, eyebrow: str, title: str, subtitle: str, body: str) -> str:
    return f"""
    <section class="page">
      <header class="page-top"><span>OPSDESK / BUILD WITH CODEX</span><span>{number:02d} / 10</span></header>
      <div class="section-intro"><p class="eyebrow">{eyebrow}</p><h1>{title}</h1><p class="subtitle">{subtitle}</p></div>
      {body}
      <footer class="page-footer"><span>OpsDesk Evidence Pack</span><span>22 December 2026</span></footer>
    </section>"""


def build_html() -> str:
    cover = f"""
    <section class="page cover">
      <div class="cover-grid">
        <div class="cover-copy">
          <div class="brand-mark">O</div>
          <p class="cover-kicker">GEEKSFORGEEKS x OPENAI / BUILD WITH CODEX</p>
          <h1>OpsDesk</h1>
          <p class="cover-title">Smart IT Incident<br>Management Platform</p>
          <p class="cover-description">A technical evidence pack documenting the product, implementation, verification record, and live deployment.</p>
          <div class="cover-rule"></div>
          <p class="cover-meta"><strong>Submission evidence</strong><br>22 December 2026</p>
        </div>
        <div class="cover-visual">
          <div class="orbit orbit-one"></div><div class="orbit orbit-two"></div>
          <div class="cover-card card-one"><span>INCIDENT</span><strong>One clear record</strong></div>
          <div class="cover-card card-two"><span>WORKFLOW</span><strong>Visible ownership</strong></div>
          <div class="cover-card card-three"><span>SERVICE TARGETS</span><strong>Tracked over time</strong></div>
          <div class="cover-caption">Internal IT work, made visible.</div>
        </div>
      </div>
      <div class="cover-links"><a href="https://github.com/Vishalkumar0509/opsdesk">Source repository</a><a href="https://opsdesk-l5tc.onrender.com/">Live application</a><a href="https://opsdesk-l5tc.onrender.com/api/health/">Service health</a></div>
      <div class="cover-footer"><span>Prepared from the OpsDesk source, recorded verification, and supplied product screenshots.</span><span>01 / 10</span></div>
    </section>"""

    overview = section_page(
        2,
        "01 / PRODUCT",
        "A shared record for internal IT work",
        "OpsDesk brings incident intake, ownership, history, and service targets into one focused workflow for a small IT team.",
        """
        <div class="two-col overview-grid">
          <article class="feature-card accent-card"><p class="card-label">THE PROBLEM</p><h2>Requests fragment across channels</h2><p>When technical issues arrive through chat, email, and direct messages, teams can lose context, ownership, urgency, and follow-up. Leads have limited visibility into the queue and service-target outcomes.</p><p class="fine-print">This is the product problem statement, not a measured impact claim. OpsDesk has not reported customer adoption, time savings, or reduced resolution time.</p></article>
          <article class="feature-card"><p class="card-label">THE PRODUCT</p><h2>One team, one operating view</h2><p>Employees report and follow their own issues. Responders and Team Leads manage the team's queue. Administrators oversee incidents and user access for the initial organisation.</p><div class="pill-row"><span>Intake</span><span>Workflow</span><span>SLA</span><span>History</span></div></article>
        </div>
        <div class="role-strip">
          <div><strong>Employee</strong><span>Report and follow own incidents</span></div>
          <div><strong>Responder</strong><span>Work and update the team queue</span></div>
          <div><strong>Team Lead</strong><span>Oversee queue and workload</span></div>
          <div><strong>Administrator</strong><span>Manage organisation access</span></div>
        </div>
        <div class="scope-note"><strong>Product boundary</strong><span>Single organisation and team. Public comments only. No WebSockets, AI diagnosis, integrations, or scheduled SLA processor in this MVP.</span></div>
        """,
    )

    architecture = section_page(
        3,
        "02 / ARCHITECTURE",
        "A same-origin application with server-owned rules",
        "The browser presents the workflow; Django remains the authority for authentication, permissions, incident state, and SLA records.",
        """
        <div class="architecture-flow">
          <div class="arch-node browser-node"><span class="node-index">01</span><h2>Browser</h2><p>React interface<br>Vite-built assets</p><small>Session cookie + CSRF</small></div>
          <div class="arch-arrow"><span>HTTPS</span><b>›</b></div>
          <div class="arch-node edge-node"><span class="node-index">02</span><h2>Render app</h2><p>Nginx serves SPA<br>same-origin proxy</p><small>/api/ and /admin/</small></div>
          <div class="arch-arrow"><span>WSGI</span><b>›</b></div>
          <div class="arch-node api-node"><span class="node-index">03</span><h2>Django API</h2><p>DRF + Gunicorn<br>role-scoped services</p><small>Validation, workflow, audit, SLA</small></div>
          <div class="arch-arrow"><span>SQL</span><b>›</b></div>
          <div class="arch-node db-node"><span class="node-index">04</span><h2>Neon PostgreSQL</h2><p>Incidents, users,<br>comments, history</p><small>Production database</small></div>
        </div>
        <div class="tech-grid">
          <div><span>FRONTEND</span><strong>React 19.3.1</strong><small>Vite 8.4.4, session-aware fetch</small></div>
          <div><span>BACKEND</span><strong>Django 6.1.4</strong><small>DRF 3.18.1, Gunicorn in production</small></div>
          <div><span>LOCAL DEVELOPMENT</span><strong>Docker Compose</strong><small>Vite, Django, PostgreSQL with health checks</small></div>
          <div><span>PRODUCTION</span><strong>Render + Neon</strong><small>Nginx + Gunicorn app and PostgreSQL database</small></div>
        </div>
        <p class="diagram-note">Production configuration uses HTTPS redirects, secure session and CSRF cookies, explicit hosts/origins, and PostgreSQL TLS settings. The public health endpoint returned a healthy database result during this review.</p>
        """,
    )

    auth = section_page(
        4,
        "03 / AUTHENTICATION",
        "Session authentication and employee registration",
        "Django sessions and CSRF protect the browser API. Public registration creates an Employee account; privileged roles are assigned by an Administrator.",
        f"""
        <figure class="exhibit">{image('signin', 'User-supplied sign-in page with a Create an account entry point')}<figcaption><span>FIGURE 01</span>Supplied sign-in screenshot. The Create an account link is visible; this image does not show a completed registration.</figcaption></figure>
        <div class="evidence-band"><div><strong>Bootstrap</strong><span>CSRF token, then current-session lookup</span></div><div><strong>Safe writes</strong><span>Same-origin cookies and CSRF header</span></div><div><strong>Registration</strong><span>Backend assigns Employee role and starts a session</span></div></div>
        """,
    )

    dashboard = section_page(
        5,
        "04 / EMPLOYEE DASHBOARD",
        "A role-scoped operational snapshot",
        "The dashboard reports incident totals, open and unassigned work, status and priority distributions, SLA milestone counts, activity, and staff workload for authorized roles.",
        f"""
        <figure class="exhibit">{image('dashboard', 'Supplied employee dashboard screenshot showing an empty state and zero-valued metrics')}<figcaption><span>FIGURE 02</span>Supplied Employee dashboard screenshot at an empty-data state. Account identity is redacted.</figcaption></figure>
        <div class="two-col compact-cards"><article><strong>Open definition</strong><p>New, Triaged, In Progress, and Waiting. Resolved and Closed are not counted as open.</p></article><article><strong>Employee privacy</strong><p>Employee metrics and activity are scoped to their own incidents; the workload section is hidden for Employees.</p></article></div>
        """,
    )

    incidents = section_page(
        6,
        "05 / INCIDENT INTAKE",
        "Create, find, and follow incidents",
        "Employees can report technical problems and see the incidents permitted by their account. Staff can use the same queue with team visibility.",
        f"""
        <figure class="exhibit">{image('incidents', 'Supplied Employee incidents page showing the incident list, local search, and creation form')}<figcaption><span>FIGURE 03</span>Supplied incidents screenshot. The capture shows an empty list and part of the creation form; it is not evidence of a submitted incident.</figcaption></figure>
        <div class="evidence-band"><div><strong>Intake fields</strong><span>Title, description, category, affected service</span></div><div><strong>Reference</strong><span>Generated by the server with a uniqueness constraint</span></div><div><strong>Search</strong><span>Client-side filter over records already loaded</span></div></div>
        """,
    )

    admin_create = section_page(
        7,
        "06 / ADMINISTRATION",
        "Administrator-only account creation",
        "User management reuses Django's user model, session authentication, CSRF, and role checks enforced by the backend.",
        f"""
        <figure class="exhibit">{image('admin_create', 'Supplied Administrator user-management screenshot showing the create-user form')}<figcaption><span>FIGURE 04</span>Supplied Administrator screenshot showing user creation fields. Account identity is redacted.</figcaption></figure>
        <div class="two-col compact-cards"><article><strong>Account fields</strong><p>Username, temporary password, role, and optional profile fields. Passwords are validated and hashed by Django.</p></article><article><strong>Authorization</strong><p>Backend endpoints are Administrator-only. Employee navigation is hidden for usability, but API permissions are the security boundary.</p></article></div>
        """,
    )

    admin_list = section_page(
        8,
        "07 / ACCESS MANAGEMENT",
        "Roles and account status in one place",
        "Administrators can manage roles, account activation, and password resets without exposing password hashes through the API.",
        f"""
        <figure class="exhibit">{image('admin_list', 'Supplied Administrator user list with account details redacted and role, status, and access controls visible', 'wide-exhibit')}<figcaption><span>FIGURE 05</span>Supplied user-list screenshot. Account identifier and email are redacted. Visible controls are visual evidence, not by themselves proof of a successful action.</figcaption></figure>
        <div class="evidence-band"><div><strong>Role update</strong><span>Validated against the approved four-role set</span></div><div><strong>Activation</strong><span>Self-deactivation and last-active-Administrator safeguards</span></div><div><strong>Password reset</strong><span>Django validators; no password returned</span></div></div>
        <p class="page-note">Earlier recorded WSL Docker/browser verification covers listing, creation, role updates, deactivation/reactivation, password reset, Employee navigation privacy, and an Employee API denial.</p>
        """,
    )

    verification = section_page(
        9,
        "08 / VERIFICATION",
        "What was tested, and where",
        "Test results are labelled by database and verification source so that local checks are not presented as production evidence.",
        """
        <div class="verification-grid">
          <article class="result-card result-primary"><p class="card-label">CURRENT SOURCE / CODEX</p><div class="big-result">88 / 88</div><h2>Backend tests passed</h2><p>Run during pack preparation using an in-memory SQLite settings override. Django's test runner also reported no system-check issues.</p><span class="status-tag">SQLite - locally verified</span></article>
          <article class="result-card"><p class="card-label">RECORDED WSL DOCKER CHECK</p><div class="big-result">39 / 39</div><h2>Frontend tests passed</h2><p>Previously recorded in the Phase 4 user-management evidence, with a successful Vite production build.</p><span class="status-tag">Historical WSL record</span></article>
          <article class="result-card"><p class="card-label">POSTGRESQL HISTORY</p><div class="big-result">81 / 81</div><h2>Earlier backend run</h2><p>Recorded on 20 December 2026 before public registration was added. This is not a current 88-test PostgreSQL claim.</p><span class="status-tag">Historical PostgreSQL record</span></article>
        </div>
        <div class="live-check"><span class="live-dot"></span><div><strong>Public health check observed 22 Dec 2026</strong><p>The live endpoint returned <code>{"status":"ok","database":"ok"}</code>. The public app opened to the sign-in screen. No login or write action was performed during this review.</p></div></div>
        <div class="ci-evidence"><strong>Hosted GitHub Actions: 5 successful runs verified</strong><span>51020672814 · 50796170339 · 50794442877 · 50769995047 · 50622027609</span></div>
        <p class="page-note">Hosted workflow success is separate from the local test results above and the production health observation. No concurrency stress test, production-scale performance test, security certification, or full authenticated production smoke test is claimed.</p>
        """,
    )

    reviewer = section_page(
        10,
        "09 / REVIEWER GUIDE",
        "Start with the public app",
        "The links below point to the submitted source, running application, and database-aware health endpoint.",
        """
        <div class="review-links"><a href="https://github.com/Vishalkumar0509/opsdesk"><span>01</span><div><small>PUBLIC SOURCE</small><strong>github.com/Vishalkumar0509/opsdesk</strong></div><b>OPEN</b></a><a href="https://opsdesk-l5tc.onrender.com/"><span>02</span><div><small>LIVE APPLICATION</small><strong>opsdesk-l5tc.onrender.com</strong></div><b>OPEN</b></a><a href="https://opsdesk-l5tc.onrender.com/api/health/"><span>03</span><div><small>HEALTH ENDPOINT</small><strong>/api/health/</strong></div><b>OPEN</b></a></div>
        <div class="reviewer-steps"><div><strong>Employee path</strong><p>Open the app, choose Create an account, register as an Employee, then explore the role-scoped dashboard and incident intake.</p></div><div><strong>Administrator path</strong><p>Administrator user management requires an Administrator account provisioned by the project owner. No credentials are embedded in this pack.</p></div></div>
        <div class="closing-note"><strong>Challenge lifecycle</strong><p>Understand → Plan → Build → Test → Review → Document → Ship → Automate. See the repository evidence index for stage-specific records and the five hosted workflow run links.</p></div>
        <div class="limitations"><strong>Known boundaries</strong><span>Single-team MVP</span><span>Public comments only</span><span>No scheduled SLA worker</span><span>No AI or external integrations</span><span>No measured business impact</span></div>
        """,
    )

    styles = """
    @page { size: A4 landscape; margin: 0; }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; color: #183044; background: #eaf0f2; font-family: Arial, 'Segoe UI', sans-serif; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    body { font-size: 10pt; }
    .page { width: 297mm; height: 210mm; position: relative; overflow: hidden; padding: 14mm 18mm 13mm; background: #f7f9fa; page-break-after: always; break-after: page; }
    .page:last-child { page-break-after: auto; break-after: auto; }
    .page:not(.cover)::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2.2mm; background: #137368; }
    .page-top { display: flex; justify-content: space-between; color: #708493; letter-spacing: 1.5px; font-size: 7pt; font-weight: 700; }
    .section-intro { margin-top: 8mm; margin-bottom: 7mm; }
    .eyebrow, .card-label { margin: 0 0 2mm; color: #137368; font-size: 7.3pt; line-height: 1.3; font-weight: 700; letter-spacing: 1.7px; }
    h1 { margin: 0; color: #142b3a; font-size: 26pt; line-height: 1.08; letter-spacing: -.7px; }
    .subtitle { margin: 2.5mm 0 0; max-width: 245mm; color: #566d7c; font-size: 11pt; line-height: 1.4; }
    h2 { margin: 0 0 2mm; color: #172f42; font-size: 15pt; line-height: 1.2; }
    p { margin: 0 0 2mm; line-height: 1.45; }
    .page-footer { position: absolute; left: 18mm; right: 18mm; bottom: 5mm; display: flex; justify-content: space-between; color: #81909a; font-size: 7pt; border-top: 1px solid #dce5e8; padding-top: 2.5mm; }
    .cover { color: #fff; background: #102638; padding: 0; }
    .cover::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 3mm; background: #1ea594; }
    .cover-grid { position: absolute; inset: 0; display: grid; grid-template-columns: 1.04fr .96fr; }
    .cover-copy { padding: 24mm 14mm 20mm 22mm; position: relative; z-index: 2; }
    .brand-mark { width: 15mm; height: 15mm; border-radius: 4mm; background: #1b897d; display: grid; place-items: center; font-size: 22pt; font-weight: 700; margin-bottom: 13mm; }
    .cover-kicker { margin: 0 0 5mm; color: #66cabb; font-size: 8pt; font-weight: 700; letter-spacing: 2px; }
    .cover h1 { color: #fff; font-size: 43pt; line-height: 1; letter-spacing: -1.5px; }
    .cover-title { margin: 5mm 0; color: #dce8ed; font-size: 23pt; line-height: 1.22; font-weight: 600; }
    .cover-description { max-width: 116mm; color: #b6c7d0; font-size: 11pt; line-height: 1.5; }
    .cover-rule { width: 78mm; height: 1px; background: #436170; margin: 9mm 0 5mm; }
    .cover-meta { color: #b8cbd4; font-size: 9pt; line-height: 1.6; }
    .cover-meta strong { color: #fff; }
    .cover-visual { position: relative; overflow: hidden; background: linear-gradient(140deg,#17374a,#0d202f); }
    .cover-visual::after { content: ''; position: absolute; width: 150mm; height: 150mm; border-radius: 50%; border: 1px solid rgba(117,205,190,.18); right: -54mm; top: 13mm; }
    .orbit { position: absolute; border: 1px solid rgba(117,205,190,.17); border-radius: 50%; }
    .orbit-one { width: 130mm; height: 130mm; right: -29mm; top: 35mm; }
    .orbit-two { width: 91mm; height: 91mm; right: -9mm; top: 54mm; }
    .cover-card { position: absolute; z-index: 1; left: 25mm; right: 18mm; padding: 6mm 7mm; border: 1px solid rgba(209,233,236,.2); border-radius: 4mm; background: rgba(245,250,251,.08); box-shadow: 0 12px 25px rgba(0,0,0,.15); }
    .cover-card span { display: block; color: #69cabb; font-size: 7pt; letter-spacing: 1.7px; margin-bottom: 2mm; }
    .cover-card strong { color: #f7fbfc; font-size: 16pt; }
    .card-one { top: 38mm; transform: rotate(-3deg); }
    .card-two { top: 78mm; left: 37mm; transform: rotate(2deg); }
    .card-three { top: 119mm; transform: rotate(-1deg); }
    .cover-caption { position: absolute; bottom: 24mm; right: 21mm; color: #a9bec8; font-size: 9pt; letter-spacing: .4px; }
    .cover-links { position: absolute; left: 22mm; bottom: 7mm; display: flex; gap: 8mm; z-index: 3; }
    .cover-links a { color: #84dbce; text-decoration: none; font-size: 8pt; }
    .cover-footer { position: absolute; left: 125mm; right: 18mm; bottom: 7mm; display: flex; justify-content: space-between; color: #79909d; font-size: 7pt; }
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }
    .feature-card { background: #fff; border: 1px solid #d9e4e8; border-radius: 3mm; padding: 6mm 7mm; box-shadow: 0 7px 20px rgba(20,43,58,.04); }
    .feature-card p { color: #526a79; font-size: 10pt; }
    .accent-card { border-top: 2mm solid #148175; }
    .fine-print { margin-top: 4mm; padding-top: 3mm; border-top: 1px solid #e5ecef; color: #748590 !important; font-size: 8pt !important; }
    .pill-row { display: flex; flex-wrap: wrap; gap: 2mm; margin-top: 5mm; }
    .pill-row span, .limitations span { border: 1px solid #cfe2df; border-radius: 99px; padding: 1.5mm 3mm; background: #f1f8f7; color: #17685f; font-size: 8pt; }
    .role-strip { margin-top: 6mm; display: grid; grid-template-columns: repeat(4,1fr); border: 1px solid #d9e4e8; border-radius: 3mm; overflow: hidden; background: #fff; }
    .role-strip div { padding: 4mm 5mm; border-right: 1px solid #e2eaed; }
    .role-strip div:last-child { border: 0; }
    .role-strip strong, .role-strip span { display: block; }
    .role-strip strong { color: #173348; font-size: 10pt; margin-bottom: 1.5mm; }
    .role-strip span { color: #617582; font-size: 8pt; line-height: 1.35; }
    .scope-note { display: flex; gap: 5mm; align-items: center; margin-top: 5mm; padding: 3.5mm 5mm; background: #e7f2f0; border-left: 1.5mm solid #148175; border-radius: 1.5mm; font-size: 8.5pt; color: #405d68; }
    .scope-note strong { color: #12463f; white-space: nowrap; }
    .architecture-flow { display: grid; grid-template-columns: 1fr 14mm 1fr 14mm 1fr 14mm 1fr; align-items: center; gap: 1.5mm; margin: 5mm 0 6mm; }
    .arch-node { min-height: 43mm; position: relative; padding: 5mm 4mm 4mm; border: 1px solid #d8e3e8; border-radius: 3mm; background: #fff; }
    .arch-node h2 { margin: 2mm 0 1.5mm; font-size: 13pt; }
    .arch-node p { margin: 0 0 2mm; color: #526a79; font-size: 8.5pt; line-height: 1.35; }
    .arch-node small { color: #66808b; font-size: 7pt; }
    .node-index { position: absolute; right: 4mm; top: 4mm; color: #91a3ac; font-size: 7pt; font-weight: 700; }
    .browser-node { border-top: 1.5mm solid #117b70; }
    .edge-node { border-top: 1.5mm solid #2d7790; }
    .api-node { border-top: 1.5mm solid #344f70; }
    .db-node { border-top: 1.5mm solid #598160; }
    .arch-arrow { text-align: center; color: #137368; }
    .arch-arrow span { display: block; color: #6d818e; font-size: 7pt; margin-bottom: 1mm; }
    .arch-arrow b { font-size: 25pt; line-height: 1; }
    .tech-grid { display: grid; grid-template-columns: repeat(4,1fr); gap: 3mm; }
    .tech-grid div { padding: 3mm 4mm; background: #edf3f4; border-radius: 2mm; }
    .tech-grid span, .tech-grid strong, .tech-grid small { display: block; }
    .tech-grid span { color: #137368; font-size: 6.5pt; letter-spacing: 1.2px; font-weight: 700; }
    .tech-grid strong { margin: 1.5mm 0; color: #183044; font-size: 10pt; }
    .tech-grid small { color: #637986; font-size: 7pt; line-height: 1.3; }
    .diagram-note, .page-note { margin-top: 5mm; color: #607581; font-size: 8pt; line-height: 1.4; }
    .exhibit { margin: 0 auto; text-align: center; }
    .screenshot { display: block; max-width: 100%; max-height: 112mm; width: auto; height: auto; object-fit: contain; margin: 0 auto; border: 1px solid #d8e2e6; box-shadow: 0 8px 24px rgba(17,43,59,.12); background: #fff; }
    .wide-exhibit .screenshot { max-width: 100%; max-height: 76mm; }
    figcaption { margin-top: 2mm; text-align: left; color: #72838c; font-size: 7.4pt; line-height: 1.35; }
    figcaption span { display: inline-block; margin-right: 3mm; color: #137368; font-size: 6.8pt; font-weight: 700; letter-spacing: 1px; }
    .evidence-band { display: grid; grid-template-columns: repeat(3,1fr); gap: 3mm; margin-top: 4mm; }
    .evidence-band div { padding: 3mm 4mm; background: #eaf3f2; border-radius: 2mm; }
    .evidence-band strong, .evidence-band span { display: block; }
    .evidence-band strong { margin-bottom: 1mm; color: #174b46; font-size: 9pt; }
    .evidence-band span { color: #5d727d; font-size: 7.5pt; line-height: 1.3; }
    .compact-cards { margin-top: 4mm; }
    .compact-cards article { padding: 3mm 4mm; background: #fff; border: 1px solid #dce6e9; border-radius: 2mm; }
    .compact-cards strong { color: #174b46; font-size: 9pt; }
    .compact-cards p { margin: 1mm 0 0; color: #5c707c; font-size: 8pt; line-height: 1.35; }
    .verification-grid { display: grid; grid-template-columns: repeat(3,1fr); gap: 4mm; }
    .result-card { min-height: 61mm; background: #fff; border: 1px solid #dce5e8; border-radius: 3mm; padding: 5mm; }
    .result-primary { border-top: 2mm solid #137368; }
    .result-card .card-label { font-size: 6.7pt; }
    .big-result { color: #137368; font-size: 25pt; font-weight: 700; letter-spacing: -1px; margin: 2mm 0; }
    .result-card h2 { font-size: 12pt; margin-bottom: 2mm; }
    .result-card p:not(.card-label) { color: #5c707c; font-size: 8pt; line-height: 1.4; }
    .status-tag { display: inline-block; margin-top: 2mm; color: #166c62; background: #e9f5f2; border-radius: 99px; padding: 1.5mm 3mm; font-size: 7pt; font-weight: 700; }
    .live-check { margin-top: 5mm; display: flex; align-items: flex-start; gap: 3mm; padding: 3.5mm 4mm; background: #e7f2f0; border: 1px solid #d1e5e1; border-radius: 2mm; }
    .live-dot { flex: 0 0 3mm; width: 3mm; height: 3mm; border-radius: 50%; background: #148175; margin-top: 1mm; box-shadow: 0 0 0 2mm #d0ebe5; }
    .live-check strong { color: #164840; font-size: 9pt; }
    .live-check p { margin: 1mm 0 0; color: #526c73; font-size: 8pt; }
    .ci-evidence { margin-top: 3mm; display: flex; justify-content: space-between; gap: 4mm; padding: 3mm 4mm; background: #edf2f5; border-radius: 2mm; color: #304958; font-size: 8pt; }
    .ci-evidence strong { white-space: nowrap; }
    .ci-evidence span { text-align: right; }
    code { font-family: Consolas, monospace; color: #104f49; font-size: 8pt; }
    .review-links { display: grid; gap: 3mm; }
    .review-links a { display: flex; align-items: center; gap: 5mm; padding: 4mm 5mm; color: #183044; text-decoration: none; background: #fff; border: 1px solid #dce6e9; border-radius: 2mm; }
    .review-links a > span { color: #148175; font-size: 15pt; font-weight: 700; }
    .review-links a div { flex: 1; }
    .review-links small, .review-links strong { display: block; }
    .review-links small { color: #71838d; letter-spacing: 1.2px; font-size: 6.7pt; }
    .review-links strong { margin-top: 1mm; color: #173348; font-size: 10.5pt; }
    .review-links b { color: #137368; font-size: 7pt; letter-spacing: 1px; }
    .reviewer-steps { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; margin-top: 5mm; }
    .reviewer-steps div { padding: 4mm; background: #edf3f4; border-radius: 2mm; }
    .reviewer-steps strong { color: #174b46; font-size: 9pt; }
    .reviewer-steps p { margin: 1.5mm 0 0; color: #5d707b; font-size: 8pt; }
    .closing-note { margin-top: 5mm; padding: 4mm 5mm; background: #102638; border-radius: 2mm; color: #fff; }
    .closing-note strong { color: #80d6c9; font-size: 9pt; }
    .closing-note p { margin: 1mm 0 0; color: #d2e0e5; font-size: 8pt; }
    .limitations { display: flex; align-items: center; gap: 2mm; margin-top: 4mm; }
    .limitations strong { margin-right: 2mm; color: #526875; font-size: 7pt; }
    .limitations span { padding: 1mm 2mm; font-size: 6.5pt; }
    @media screen { .page { margin: 8mm auto; box-shadow: 0 8px 30px rgba(15,40,55,.15); } }
    """

    return f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>OpsDesk Evidence Pack</title><style>{styles}</style></head><body>{cover}{overview}{architecture}{auth}{dashboard}{incidents}{admin_create}{admin_list}{verification}{reviewer}</body></html>"


def main() -> None:
    missing = [str(path) for path in SCREENSHOTS.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing evidence images: " + ", ".join(missing))

    browser = find_browser()
    OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".opsdesk-pdf-", dir=DOCS_DIR) as temp_dir:
        temp_path = Path(temp_dir)
        html_path = temp_path / "evidence-pack.html"
        profile_path = temp_path / "browser-profile"
        html_path.write_text(build_html(), encoding="utf-8")
        command = [
            str(browser),
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile_path}",
            f"--print-to-pdf={OUTPUT_PDF.resolve()}",
            html_path.resolve().as_uri(),
        ]
        subprocess.run(command, check=True, timeout=120, capture_output=True, text=True)

    data = OUTPUT_PDF.read_bytes()
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        raise RuntimeError("Browser output does not appear to be a complete PDF.")
    if len(data) < 100_000:
        raise RuntimeError("PDF output is unexpectedly small; verify the embedded screenshots.")
    print(f"Created {OUTPUT_PDF} ({len(data):,} bytes) with {browser.name}.")


if __name__ == "__main__":
    main()
