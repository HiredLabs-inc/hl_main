# BUG-024: Participants with no current step don't appear on the pipeline

- **Status:** Fixed
- **Severity:** Medium
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, 4d8a610 and 219cdfd, Steps 3 and 5: everyone gets an enrollment, participants with no step go to Intake › Triage, and the dashboard lists enrollments instead of phases; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:** every table filters on `participant.current_step.phase == phase`. A participant whose step is empty, or whose step was deleted, isn't listed anywhere, so staff lose track of them.

## Root Cause

- **Where:** `cold_apply/templates/cold_apply/participant_list.html`; `Participant.current_step` is nullable with `on_delete=SET_NULL`

## Fix

- **Fix idea:** add an "Unassigned" group. The staff redesign replaces this page anyway.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`feature/cold-apply-staff-redesign`, 4d8a610 and 219cdfd, Steps 3 and 5: everyone gets an enrollment, participants with no step go to Intake › Triage, and the dashboard lists enrollments instead of phases; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
