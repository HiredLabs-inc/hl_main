# BUG-027: Veteran status button is superuser-only, the view is staff-only

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, 8adb309; merged into develop; deployed with the next release

## Symptoms

- **Problem:** the button and the view disagree, so the button hides a page that any staff user can still open by URL. Superseded by BUG-021's permission.

## Root Cause

- **Where:** `participant_detail.html` (`{% if user.is_superuser %}`) vs `userprofile/views.py` `update_veteran_status_view` (`@staff_required`)

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`feature/cold-apply-staff-redesign`, 8adb309; merged into develop; deployed with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
