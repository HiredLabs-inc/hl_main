# BUG-019: A request can hit a closed database connection

- **Status:** Fixed
- **Severity:** Medium
- **Area:** settings
- **Reported:** 2026-10-17
- **Updated:** 2026-10-23
- **Related:** mitigated; `fix/medium-bugs-2`, 6c855b9

## Symptoms

- **Problem:** the request returned 500 with `django.db.utils.OperationalError: the connection is closed`, raised by psycopg on allauth's unique-email check (the first query in form validation). The same form posted 8 s later succeeded. Earlier requests on the same instance (login, home page, sign-up GET) were fine.

## Root Cause

- **Where:** `hl-stage-web`, `POST /accounts/sign-up/` at 2026-10-18 01:52:18 UTC (instance ending `f9fb8e`)

## Fix

- **Fix idea:** if it happens again, compare instance and thread timing. Options: set `CONN_MAX_AGE` with `CONN_HEALTH_CHECKS = True` so dead connections are replaced, or check what in the request could close the connection (gunicorn `gthread`, 8 threads).
- **Fix notes:** the cause is still unknown, so this is a mitigation. `cloud.py` sets `CONN_MAX_AGE = 60` and `CONN_HEALTH_CHECKS = True`. A reused connection is checked before a request uses it, and a closed one is replaced. It hadn't recurred by 2026-10-23: the logs show only the 2026-10-18 error on stage, and none on prod. Peak Cloud SQL connections over that week were 3 on each, against about 25 allowed on `db-f1-micro`. Reopen if `the connection is closed` appears in the logs again, or if connections near the limit.

## Verification

- **Checked:** Cloud SQL `hl-stage-sql` was `RUNNABLE` (activation policy `ALWAYS`) with no operations after 01:07 UTC, and its logs show only autovacuum around 01:52, with no terminated connections. `DATABASES` in `cloud.py` sets no `CONN_MAX_AGE`, so Django should open a new connection per request. The cause is not known. psycopg raising "is closed" (rather than "server closed the connection unexpectedly") means the client already had the connection marked closed before the query ran.

## Changelog

- 2026-10-17 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (mitigated; `fix/medium-bugs-2`, 6c855b9) · **Found:** 2026-10-17, stage sign-up test after build 8f748ade (46858e2) · **Suspected:** seen once, not reproduced
