# BUG-029: Dead or misleading code in the cold_apply staff pages

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, 3766a04; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:**
  - `templates/staff.html` has a Bootstrap navbar in `block content`. All 23 cold_apply templates that extend it override `content`, so the navbar never renders.
  - `participant_detail.html` calls `new bootstrap.Collapse(...)` on `#jobs-panel-new-jobs`. Bootstrap isn't loaded and the element no longer exists (the panels are `<details>`).
  - `templates/cold_apply/index.html` is an old to-do list and isn't routed.
  - `ParticipantListView.model = Phase` although it lists Participants. `ParticipantDetailView` fetches the participant again instead of using `self.object`.
  - The URL `companiies/<pk>/update/` is misspelled.

## Root Cause

- **Where:** `cold_apply/`

## Fix

- **Fix idea:** remove these as part of the staff redesign.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`feature/cold-apply-staff-redesign`, 3766a04; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
