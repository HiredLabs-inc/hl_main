# BUG-005: `Profile.service_package` hard-codes `default=1`

- **Status:** Fixed
- **Severity:** Medium
- **Area:** userprofile
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/medium-bugs`, fec8b7c; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** every new Profile points at ServicePackage pk=1. On a fresh database, in tests, or if that row is ever deleted, creating a Profile fails with a foreign-key error. This broke the old onboarding tests and `load_dev_data` (worked around in that command on `feature/signup-login-redesign`).

## Root Cause

- **Where:** `userprofile/models.py:31`

## Fix

- **Fix idea:** `default=None`, or a callable that looks the package up by name, plus a data migration that seeds the packages.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/medium-bugs`, fec8b7c; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
