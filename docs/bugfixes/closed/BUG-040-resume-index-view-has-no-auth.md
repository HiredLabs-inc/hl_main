# BUG-040: Resume index view has no auth and always crashes

- **Status:** Fixed
- **Severity:** Medium
- **Area:** resume
- **Reported:** 2026-10-22
- **Updated:** 2026-10-22
- **Related:** `fix/medium-bugs-2`, 9d2d6c2

## Symptoms

- **Problem:** the view has no login or permission check, and it loads every `Organization`, `Experience`, `Bullet`, `Education`, etc. with no owner filter. Today it raises `NameError` because `overview` is commented out (line 21) but still used in the context (line 38), so every request returns a 500. If someone fixes just the `NameError`, anyone, including anonymous visitors, could see every participant's resume data.

## Root Cause

- **Where:** `resume/views.py:20` `index`, routed at `/resume/resumes/<pk>` (`resume/urls.py:7`)

## Fix

- **Fix idea:** delete the view and URL if nothing uses them (cold_apply has the real resume tools). Otherwise add `staff_required` and filter by owner.
- **Fix:** nothing linked to it, so the view, `resume/urls.py`, the `resume/` include and `resume/templates/resume/index.html` were deleted. Test: `cold_apply/tests/test_access.py` `test_old_resume_index_is_gone`.

## Changelog

- 2026-10-22 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/medium-bugs-2`, 9d2d6c2) · **Found:** 2026-10-22, DES-005 (volunteer logins) code survey
