# BUG-022: Do Not Contact badge is never shown to staff

- **Status:** Fixed
- **Severity:** Medium
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, e0b44c1, Step 7: the staff blocks moved from the participant page to the staff workspace, which shows the badge; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:** the check is whether the **participant** is staff, not the viewer. Participants are never staff, so staff never see "Do Not Contact".

## Root Cause

- **Where:** `cold_apply/templates/cold_apply/participant_detail.html` (`{% if object.user.is_staff %}` around the DNC badge)

## Fix

- **Fix idea:** use `{% if user.is_staff %}`.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`feature/cold-apply-staff-redesign`, e0b44c1, Step 7: the staff blocks moved from the participant page to the staff workspace, which shows the badge; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
