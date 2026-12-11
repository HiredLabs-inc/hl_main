# BUG-044: Changing resume overview returns error 500

- **Status:** Fixed
- **Severity:** High
- **Area:** cold_apply
- **Reported:** 2026-10-23
- **Updated:** 2026-10-23
- **Related:** `fix/resume-preview`, b89bcf6; root cause 7c1aac0

## Symptoms

- **Problem:** The "Preview Content" button works and takes users to a preview of the resume content. The interface to add an overview works, but when a user selects
the AI generated option, or when trying to edit/delete an existing overview, a 500 error is thrown, and the logs show
"...TemplateDoesNotExist: cold_apply/overview_update.html"

## Root Cause

- **Where:** In staging: `/cold_apply/overviews/1/`  

## Fix

- **Fix idea:** investigate where and why the overview_update.html is referenced. If it is needed, make sure it exists.
If it doesn't exist, make it. If it is not needed, remove the reference(s) to it.
- **Fix:** Root cause for BUG-044 to BUG-048: `resume/templates/resume/base_resume.html` stopped loading htmx and Alpine (7c1aac0 commented out the script tags), so the preview's hx-/Alpine controls fell back to plain links or did nothing. The preview now loads them from a new Vite entry, `frontend/src/resume_preview.js` (no CSS); the PDF render doesn't. For this bug, added the missing full-page `overview_detail.html`, `overview_update.html` and `overview_delete.html`, so the views no longer 500 when reached without htmx. Tests: `cold_apply/tests/test_views.py` (`ResumePreviewEditViewsTest`, `TailoredResumeViewTestCase`, browser test `test_preview_controls`).

## Changelog

- 2026-10-23 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** High · **Status:** Fixed (`fix/resume-preview`, b89bcf6; root cause 7c1aac0) · **Found:** 2026-10-23 16:41:52.381 PDT
