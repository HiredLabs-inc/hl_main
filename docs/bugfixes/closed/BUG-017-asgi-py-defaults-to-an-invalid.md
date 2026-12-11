# BUG-017: `asgi.py` defaults to an invalid settings module

- **Status:** Fixed
- **Severity:** Low
- **Area:** settings
- **Reported:** 2026-10-17
- **Updated:** 2026-10-17
- **Related:** `fix/low-bugs`, f670412; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** `hl_main/settings/` has no `__init__.py` defining settings, so running ASGI without `DJANGO_SETTINGS_MODULE` set fails at startup. Nothing runs ASGI today (Cloud Run uses WSGI), so it has no effect yet.

## Root Cause

- **Where:** `hl_main/asgi.py:14` (`setdefault('DJANGO_SETTINGS_MODULE', 'hl_main.settings')`)

## Fix

- **Fix idea:** match `wsgi.py` (`hl_main.settings.prod`) or delete `asgi.py` if it isn't needed.

## Changelog

- 2026-10-17 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, f670412; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-17, while fixing BUG-006
