# BUG-012: Stale test modules never run

- **Status:** Fixed
- **Severity:** Low
- **Area:** tests
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/low-bugs`, 3c255aa; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** Django's test discovery only picks up `test*.py`, so these files never run. They also use fields that no longer exist (`Participant.name`, `email`, `uploaded_resume`; `Profile.nickname`).

## Root Cause

- **Where:** `cold_apply/tests/cold_apply_models_test.py`, `userprofile/tests/up_models_test.py`, and also `releases/tests/releases_models_test.py`. All three were deleted

## Fix

- **Fix idea:** delete them, or rename to `test_*.py` and rewrite with the factories in `cold_apply/tests/factories.py`.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, 3c255aa; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
