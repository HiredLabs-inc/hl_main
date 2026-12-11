# BUG-028: Profile admin search raises FieldError

- **Status:** Fixed
- **Severity:** Low
- **Area:** userprofile
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, 8adb309; merged into develop; deployed with the next release

## Symptoms

- **Problem:** it lists `"user"` (a ForeignKey, so `icontains` is invalid) and `"nickname"` (no longer a field). Any search in the Profile admin should raise FieldError. `list_filter = ("user", ...)` also lists every user as a filter.

## Root Cause

- **Where:** `userprofile/admin.py` `ProfileAdmin.search_fields`

## Fix

- **Fix idea:** `search_fields = ("user__email", "user__first_name", "user__last_name", "city", "state")`, and drop `user` from `list_filter`.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`feature/cold-apply-staff-redesign`, 8adb309; merged into develop; deployed with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review · **Suspected:** read from code, not reproduced
