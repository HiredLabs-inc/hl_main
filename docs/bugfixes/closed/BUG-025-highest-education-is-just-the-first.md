# BUG-025: "Highest Education" is just the first Education row

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, e0b44c1, Step 7: the label is now "Education" and lists every entry; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:** `Education` has no ordering, so this is whichever row the database returns first.

## Root Cause

- **Where:** `cold_apply/views.py` `ParticipantDetailView.get_context_data` (`Education.objects.filter(...).first()`)

## Fix

- **Fix idea:** order by degree level, or rename the label.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`feature/cold-apply-staff-redesign`, e0b44c1, Step 7: the label is now "Education" and lists every entry; merged into develop in 88e3475 and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
