# BUG-004: `home_view` 500 for non-staff without a Participant

- **Status:** Fixed
- **Severity:** Medium
- **Area:** cold_apply
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/medium-bugs`, 72952ee; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** `request.user.participant.id` raises RelatedObjectDoesNotExist for a verified user who hasn't finished onboarding.

## Root Cause

- **Where:** `cold_apply/views.py` `home_view` (`# TODO handle no profile`)

## Fix

- **Fix idea:** redirect to `userprofile:user_home`, which already routes to onboarding.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/medium-bugs`, 72952ee; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
