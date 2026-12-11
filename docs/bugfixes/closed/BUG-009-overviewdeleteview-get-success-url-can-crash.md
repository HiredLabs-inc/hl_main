# BUG-009: `OverviewDeleteView.get_success_url` can crash

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/low-bugs`, c341879; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** `self.object.participant.job_set.filter(title=self.object.title).first().id` raises AttributeError when no job has that title. The overview is already deleted by then, so the user sees a 500 after a successful delete.

## Root Cause

- **Where:** `cold_apply/views.py` `OverviewDeleteView.get_success_url`

## Fix

- **Fix idea:** fall back to the participant detail page.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, c341879; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
