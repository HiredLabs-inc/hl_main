# BUG-006: `manage.py` defaults to prod settings

- **Status:** Fixed
- **Severity:** Medium
- **Area:** settings
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/medium-bugs`, fb21eee; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** running `manage.py` anywhere `DJANGO_SETTINGS_MODULE` isn't set (a host shell, a new IDE run configuration) loads prod settings. Docker Compose sets dev settings, so normal dev use isn't affected.

## Root Cause

- **Where:** `manage.py:9` (`setdefault("DJANGO_SETTINGS_MODULE", "hl_main.settings.prod")`)

## Fix

- **Fix idea:** default to `hl_main.settings.dev`; Cloud Run already sets the variable explicitly.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/medium-bugs`, fb21eee; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
