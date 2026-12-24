# Backlog

Master index of all design work for Hired Labs (hl_main). Every feature,
infrastructure task, or refactor gets a row here. Bugs are tracked separately in
[buglog.md](buglog.md).

## How this works

| Phase | Meaning | Individual doc lives in |
|---|---|---|
| Idea | Rough idea; a single row here, no doc yet | — |
| Designed | Design doc written (draft or agreed); not started | [`designed/`](designed/) |
| In Progress | Actively being built | [`active/`](active/) |
| Done | Shipped | [`archive/`](archive/) |
| Dropped | Rejected or abandoned after design; kept for the record | [`archive/`](archive/) |

**Conventions**

- **IDs:** `DES-001`, `DES-002`, … — sequential, never reused. Next free ID: **DES-021**.
  IDs up to DES-014 were `IDEA-NNN` with the same number; each doc's `Related:` line says so.
- **File names:** `<ID>-<kebab-slug>.md`, e.g. `designed/DES-010-dark-mode.md`.
- **Promoting an idea:** copy [`templates/design-template.md`](templates/design-template.md)
  into `designed/`, fill it in, and link it from the row (moving the row to *Designed*).
- **Changing phase:** `git mv` the doc into the new phase's directory, update its
  `Status:` line, update the row's Status and link — all in one commit.
- **Approval:** a doc is approved when it's marked `agreed <date>` on its
  `Status:` line and in its row's Status here. Drafts read `draft N, <date>`.
  A human's explicit instruction to implement also approves a doc; if it's still
  a draft, the agent asks the human to confirm in chat, then marks it agreed.
  Merging a doc's PR doesn't approve it. Nothing is built from an unapproved doc.
- **Done:** the doc gets `Commit:` and `Release:` lines.
- **Merging:** every change goes on its own branch from `develop` and reaches
  `develop` only through a reviewed pull request.
- **Source material** a design draws on (current forms, email texts) goes in
  [`reference/`](reference/).

---

## Backlog

| ID | Title | Area | Doc | Updated | Status |
|---|---|---|---|---|---|
| DES-001 | Email assignees about new assignments and enrollments stuck in a step | pipeline | [doc](designed/DES-001-assignee-notifications.md) | 2026-12-04 | Designed · draft 1, 2026-10-29 |
| DES-002 | Kanban view of a flow on the staff dashboard | pipeline | [doc](archive/DES-002-kanban-board.md) | 2026-10-29 | Done · agreed 2026-10-19 (recorded in DES-014) |
| DES-003 | Staff pages to list, merge and delete companies, titles and locations | cold_apply | [doc](designed/DES-003-reference-data.md) | 2026-10-29 | Designed · draft 1, 2026-10-29 |
| DES-004 | Self-service participant portal with its own access level | cold_apply | [doc](designed/DES-004-participant-portal.md) | 2026-12-04 | Designed · draft 1, 2026-10-29 |
| DES-005 | Volunteer logins (V1: invites, volunteer home, lead boards) | accounts | [doc](archive/DES-005-volunteer-logins.md) | 2026-12-15 | Done · agreed 2026-10-22 (recorded in DES-014) |
| DES-006 | Define the Nurture flow (today it's a placeholder) | pipeline | [doc](designed/DES-006-nurture-flow.md) | 2026-12-04 | Designed · draft 1, 2026-10-29 |
| DES-007 | Resume generation and keyword extraction through the hlagents provider layer | cold_apply | [doc](archive/DES-007-ai-tasks.md) | 2026-10-29 | Done · agreed 2026-10-23 (recorded in DES-014) |
| DES-008 | Move agents to Google AI APIs where possible | hlagents | [doc](archive/DES-008-gcp-agents.md) | 2026-12-05 | Done · agreed 2026-10-28 (recorded in DES-014) |
| DES-009 | Parse an uploaded resume into experience, education, companies, titles and locations | cold_apply | [doc](designed/DES-009-resume-parser.md) | 2026-11-19 | Designed · draft 1, 2026-10-29 |
| DES-010 | Add dark-mode option | whole_site | [doc](designed/DES-010-dark-mode.md) | 2026-12-04 | Designed · draft 1, 2026-10-29 |
| DES-011 | Signup: pick services (resume & job search, boot camp) and self-identify as veteran or formerly incarcerated | accounts | [doc](archive/DES-011-signup-services-and-status.md) | 2026-12-04 | Done · agreed 2026-11-30 (recorded in DES-014) |
| DES-012 | Automate boot camp cohorts: partner outreach, in-site forms, confirmations, pre-course info, reminders and countdown emails | bootcamp | [doc](archive/DES-012-bootcamp-automation.md) | 2026-12-15 | Done · agreed 2026-12-11 (draft 2, 2026-12-04; recorded in DES-014) |
| DES-013 | Modular architecture: slim images, a separate browser service, enforced app layers, reusable packages (login flow first) and a project template | whole_site | [doc](active/DES-013-modular-architecture.md) | 2026-12-24 | In Progress · agreed 2026-12-24 |
| DES-014 | Bring hl_main into line with AGENTS.md: lint, env reads, test layout, ignored files, docs system | whole_site | [doc](archive/DES-014-agents-compliance.md) | 2026-12-11 | Done · agreed 2026-12-11 |
| DES-015 | Signup and login redesign: verify email before creating the user, Turnstile, stuck-signup reminders | accounts | [doc](archive/DES-015-signup-login-redesign.md) | 2026-10-29 | Done · agreed 2026-12-11 (recorded in DES-014) |
| DES-016 | Cold Apply staff redesign: people list, flows and enrollments, staff workspace | cold_apply | [doc](archive/DES-016-cold-apply-staff-redesign.md) | 2026-10-29 | Done · agreed 2026-12-11 (recorded in DES-014) |
| DES-017 | HL Agents: a staff UI for AI search agents | hlagents | [doc](archive/DES-017-hlagents.md) | 2026-12-05 | Done · agreed 2026-10-22 (recorded in DES-014) |
| DES-018 | Upgrade grpcio (pinned at 1.56.0) to 1.83 or later, with the Google client libraries that need it: `google-auth` warns now and requires it from April 2027 | whole_site | — | 2026-12-11 | Idea |
| DES-019 | Move the Python under `cold_apply/static/scripts/` and `rates/static/scripts/` (keyword analyzer, bullet weighter, rate core) into ordinary packages: `collectstatic` publishes it, so anyone can download the source from `/static/` | whole_site | [DES-013](active/DES-013-modular-architecture.md) §3.2 | 2026-12-24 | In Progress · in DES-013 M1 |
| DES-020 | Volunteer logins V2: a Staff permissions group, and volunteers working with the participants assigned to them. Sketched in [DES-005](archive/DES-005-volunteer-logins.md) §3.5 and §3.6; build when volunteers need it | accounts | — | 2026-12-15 | Idea |
