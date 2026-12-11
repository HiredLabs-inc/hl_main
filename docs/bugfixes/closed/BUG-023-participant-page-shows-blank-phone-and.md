# BUG-023: Participant page shows blank phone and email

- **Status:** Fixed
- **Severity:** Medium
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, e0b44c1, Step 7: the broken lines were removed; the staff workspace shows the user's email and profile phone; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:** `Participant` has no `phone` or `email` field, so both always render empty.

## Root Cause

- **Where:** `cold_apply/templates/cold_apply/participant_detail.html` (`{{ object.phone }}`, `{{ object.email }}`)

## Fix

- **Fix idea:** `object.user.profile.phone` and `object.user.email`.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`feature/cold-apply-staff-redesign`, e0b44c1, Step 7: the broken lines were removed; the staff workspace shows the user's email and profile phone; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
