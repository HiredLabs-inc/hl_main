# BUG-046: Delete bullet on resume preview does nothing

- **Status:** Fixed
- **Severity:** High
- **Area:** cold_apply
- **Reported:** 2026-10-23
- **Updated:** 2026-10-23
- **Related:** `fix/resume-preview`, b89bcf6; root cause 7c1aac0

## Symptoms

- **Problem:** Clicking on the delete button next to a bullet point does nothing. It's currently set to href="#"

## Root Cause

- **Where:** In staging: `/cold_apply/overviews/1/`  

## Fix

- **Fix idea:** Button should delete the bullet without leaving the preview page, but user's should be asked to confirm deletion before going ahead with it.
- **Fix:** Root cause for BUG-044 to BUG-048: `resume/templates/resume/base_resume.html` stopped loading htmx and Alpine (7c1aac0 commented out the script tags), so the preview's hx-/Alpine controls fell back to plain links or did nothing. The preview now loads them from a new Vite entry, `frontend/src/resume_preview.js` (no CSS); the PDF render doesn't. For this bug, no template change needed: the existing `hx-post`/`hx-confirm` link works once htmx loads, and `delete_bullet` refreshes the preview. Tests: `cold_apply/tests/test_views.py` (`ResumePreviewEditViewsTest`, `TailoredResumeViewTestCase`, browser test `test_preview_controls`).

## Changelog

- 2026-10-23 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** High · **Status:** Fixed (`fix/resume-preview`, b89bcf6; root cause 7c1aac0) · **Found:** 2026-10-23
