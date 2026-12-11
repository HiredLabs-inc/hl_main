# BUG-014: `npm install` rewrites `package-lock.json`

- **Status:** Fixed
- **Severity:** Low
- **Area:** frontend
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/low-bugs`, 3efeef5; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** the committed lock file doesn't match what the container's npm produces, so every frontend start dirties the working tree. It also showed up in commit `3774ce6` on `feature/hlagents-01`.

## Root Cause

- **Where:** `frontend/package-lock.json`; the `frontend` service in `docker-compose.yml` runs `npm install` on every start

## Fix

- **Fix idea:** regenerate and commit the lock file with the container's npm version, and use `npm ci` in the compose command.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, 3efeef5; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
