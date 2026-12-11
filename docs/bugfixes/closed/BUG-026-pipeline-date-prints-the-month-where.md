# BUG-026: Pipeline date prints the month where the minutes should be

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, 219cdfd; the template was deleted; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:** `m` is the month in Django's date format; minutes are `i`.

## Root Cause

- **Where:** `cold_apply/templates/cold_apply/participant_list.html` (`date:"F j, Y: H:m:s T"`)

## Fix

- **Fix idea:** `"F j, Y H:i T"`.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`feature/cold-apply-staff-redesign`, 219cdfd; the template was deleted; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
