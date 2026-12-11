# BUG-041: `ConfirmApplicationView` is dead code

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-22
- **Updated:** 2026-10-22
- **Related:** `fix/low-bugs-3`, 9be02a6

## Symptoms

- **Problem:** a `TemplateView` with no auth. No URL points to it, and its template `confirm_application_submit.html` doesn't exist. It's left over from the dropped `Application` model.

## Root Cause

- **Where:** `cold_apply/views.py:122`

## Fix

- **Fix idea:** delete it.
- **Fix:** deleted the view. Nothing referenced it.

## Changelog

- 2026-10-22 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs-3`, 9be02a6) · **Found:** 2026-10-22, DES-005 code survey
