# BUG-032: Participant page says "Not a Veteran Veteran" for a veteran with no branch

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `fix/veteran-label`, f50f4dc

## Symptoms

- **Problem:** when `is_veteran` is true but no branch was chosen, the page prints the raw default and the missing rank: "Not a Veteran Veteran (None)". The participant sees this about themselves.

## Root Cause

- **Where:** `cold_apply/templates/cold_apply/participant_detail.html` (`{{object.user.profile.service_branch}} Veteran ({{ object.user.profile.rank_at_separation}})`); `Profile.service_branch` defaults to `"Not a Veteran"`, which isn't one of its choices

## Fix

- **Fix idea:** use `get_service_branch_display`, and skip the branch and rank when they're unset. Better, make the default `None`, since "Not a Veteran" duplicates `is_veteran`.
- **Fix:** both parts of the fix idea. `Profile.veteran_label` ("US Army Veteran (Sergeant)") leaves out an unset branch or rank; `participant_detail.html` and `userprofile/profile_view.html` (which printed the raw branch the same way) use it. `service_branch` defaults to `None` on `Profile` and `VeteranProfile`, and migration `userprofile/0025` sets rows holding "Not a Veteran" to `None`, so `person_panel.html` and `people/person.html` no longer check for that string. Tests: `userprofile/tests/test_veteran_label.py`.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/veteran-label`, f50f4dc) · **Found:** 2026-10-19, cold_apply staff redesign (Step 7 browser check)
