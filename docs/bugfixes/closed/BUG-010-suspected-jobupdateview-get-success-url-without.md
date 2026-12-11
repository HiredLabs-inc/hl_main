# BUG-010: Suspected: `JobUpdateView.get_success_url` without `?from=`

- **Status:** Won't Fix
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-16
- **Updated:** 2026-10-17
- **Related:**

## Symptoms

- **Problem:** `resolve(self.request.GET.get("from"))` only catches `Resolver404`. With no `from` parameter it calls `resolve(None)`, which may raise a different exception. Not reproduced.

## Root Cause

- **Where:** `cold_apply/views.py` `JobUpdateView.get_success_url`

## Fix

- **Fix idea:** check `from_url` before calling `resolve`, and use `url_has_allowed_host_and_scheme`.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Won't fix: not reproducible. `resolve(None)` raises `Resolver404`, which is caught, and external or `//host` values don't resolve, so they fall back too (checked 2026-10-17) · **Found:** 2026-10-16
