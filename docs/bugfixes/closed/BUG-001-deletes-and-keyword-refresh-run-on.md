# BUG-001: Deletes and keyword refresh run on GET links (CSRF)

- **Status:** Fixed
- **Severity:** High
- **Area:** cold_apply
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/bug-001-csrf-get-deletes`, 1d04bee; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** these views change data on a plain GET from an `<a href>`. A link or image on any other site can make a logged-in user's browser delete their own jobs, experience or bullets. Step 1 added owner checks, so one user can no longer delete another user's data, but this cross-site request risk remains.

## Root Cause

- **Where:**
  - Views: `cold_apply/views.py` `delete_job`, `delete_exp`, `delete_education`, `delete_bullet`, `refresh_keywords`
  - Templates: `cold_apply/templates/cold_apply/partials/job_actions.html:7`, `participant_experience_list.html:41,72`, `partials/bullet_detail_li.html:18`, `partials/bullet_preview_detail_li.html:9`, `job_detail.html:61`

## Fix

- **Fix idea:** add `@require_POST` and change the links to small POST forms (or `hx-post` with the CSRF header already set on `<body>`).

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** High · **Status:** Fixed (`fix/bug-001-csrf-get-deletes`, 1d04bee; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16, signup redesign Step 1
