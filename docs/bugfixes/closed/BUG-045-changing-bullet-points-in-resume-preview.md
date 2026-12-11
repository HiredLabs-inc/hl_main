# BUG-045: Changing bullet points in resume preview returns error 500

- **Status:** Fixed
- **Severity:** High
- **Area:** cold_apply
- **Reported:** 2026-10-23
- **Updated:** 2026-10-23
- **Related:** `fix/resume-preview`, b89bcf6; root cause 7c1aac0

## Symptoms

- **Problem:** The "Preview Content" button works and takes users to a preview of the resume content. The interface to add an overview works, but when a user selects
the AI generated option, or when trying to edit/delete an existing overview, a 500 error is thrown. See staging log at the FOUND time above.

## Root Cause

- **Where:** In staging: `/cold_apply/overviews/1/`  

## Fix

- **Fix idea:** None
- **Fix:** Root cause for BUG-044 to BUG-048: `resume/templates/resume/base_resume.html` stopped loading htmx and Alpine (7c1aac0 commented out the script tags), so the preview's hx-/Alpine controls fell back to plain links or did nothing. The preview now loads them from a new Vite entry, `frontend/src/resume_preview.js` (no CSS); the PDF render doesn't. For this bug, `BulletUpdateView` now puts `participant` in the context for the full-page `participant_update.html`, and the missing `bullet_detail.html` was added. Tests: `cold_apply/tests/test_views.py` (`ResumePreviewEditViewsTest`, `TailoredResumeViewTestCase`, browser test `test_preview_controls`).

## Changelog

- 2026-10-23 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** High · **Status:** Fixed (`fix/resume-preview`, b89bcf6; root cause 7c1aac0) · **Found:** 2026-10-23 17:04:09.362 PDT
