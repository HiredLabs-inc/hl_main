# BUG-008: `work_task` crashes on a missing task and swallows errors

- **Status:** Fixed
- **Severity:** Low
- **Area:** background_tasks
- **Reported:** 2026-10-16
- **Updated:** 2026-10-17
- **Related:** `fix/low-bugs`, 1e86a2e; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** a missing or wrong `X-Task-Id` gives `task = None`, so `task.start()` raises AttributeError and the request returns 500. If the task function raises, the error is recorded but the view still returns `{"status": "success"}`, so Cloud Tasks never retries.

## Root Cause

- **Where:** `background_tasks/queue.py` `work_task`

## Fix

- **Fix idea:** return 404 for an unknown task. Return a non-2xx response on failure if retries are wanted.
- **Fix notes:** worse than logged: `select_for_update()` ran outside a transaction, so every task request raised TransactionManagementError and returned 500 before the task ran. Background job searches never ran in dev or on Cloud Run. Fixed by locking only while marking the task as started. Unknown or missing `X-Task-Id` now returns 404. Task errors are logged and recorded, and the endpoint reports the real status, and a failed task gets a 500 so Cloud Tasks retries it (27e6374, on `feature/signup-login-redesign`). The queue is capped at 3 attempts with 60s–600s backoff (5a1d817 on develop, Terraform `retry_config`). Applied to stage and prod 2026-10-17, and both queues were checked (3 attempts, 60s–600s), so 27e6374 is safe to deploy.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, 1e86a2e; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
