# BUG-013: `load_dev_data` creates two superusers with the same email

- **Status:** Fixed
- **Severity:** Low
- **Area:** dev data
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/low-bugs`, 9032f71; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** it creates usernames `admin@admin.com` and `admin`, both with email `admin@admin.com`. Login is by email through allauth, so which account you get is ambiguous. The README says to log in as `admin` / `admin`.

## Root Cause

- **Where:** `cold_apply/management/commands/load_dev_data.py` (lines with `create_superuser`)

## Fix

- **Fix idea:** create one superuser and update the README.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, 9032f71; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
