# BUG-003: `handle_onboard_complete` can raise IntegrityError

- **Status:** Fixed
- **Severity:** Medium
- **Area:** userprofile
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/medium-bugs`, aec424e; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** it calls `Participant.objects.get_or_create(user=self.user, current_step=step)`, which looks up by both user and step. `Participant.user` is one-to-one, so if the user already has a Participant on a different step, the lookup misses, the create runs, and it raises IntegrityError. This can happen when onboarding is resubmitted or a Participant was created by hand.

## Root Cause

- **Where:** `userprofile/models.py:59` (`Profile.handle_onboard_complete`)

## Fix

- **Fix idea:** `get_or_create(user=self.user, defaults={"current_step": step})`.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/medium-bugs`, aec424e; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
