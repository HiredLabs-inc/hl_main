# BUG-007: `PRODUCTION` setting only defined in `cloud.py`

- **Status:** Fixed
- **Severity:** Low
- **Area:** settings
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/low-bugs`, 98771fb; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** `base.py`, `dev.py` and `build.py` don't define `PRODUCTION`. With `DEBUG=False` under those settings (for example `delete_task` in tests), `settings.PRODUCTION` raises AttributeError. The new `is_authorized_task_request` uses `getattr(..., False)` to avoid this.

## Root Cause

- **Where:** `hl_main/settings/cloud.py:16`; read in `background_tasks/queue.py` (`send_task_to_queue`, `delete_task`)

## Fix

- **Fix idea:** `PRODUCTION = False` in `base.py`.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, 98771fb; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
