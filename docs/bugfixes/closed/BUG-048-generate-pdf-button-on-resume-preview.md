# BUG-048: "Generate PDF" button on resume preview does nothing

- **Status:** Fixed
- **Severity:** High
- **Area:** cold_apply
- **Reported:** 2026-10-23
- **Updated:** 2026-10-23
- **Related:** `fix/resume-preview`, b89bcf6; root cause 7c1aac0

## Symptoms

- **Problem:** Clicking "Generate PDF" does nothing. The button's only handler is an Alpine `@click.prevent` (set `preview=False`, target `_blank`, submit), but `resume/templates/resume/base_resume.html` no longer loads Alpine or htmx: 7c1aac0 commented out the script tags. Same root cause as BUG-044 to BUG-047.

## Root Cause

- **Where:** In staging: resume preview (`/cold_apply/job/<job>/resume?...&preview=True`)

## Fix

- **Fix idea:** Load htmx and Alpine on the preview page, and make the button a plain submit (`name="preview" value="False" formtarget="_blank"`) so it doesn't need JS.
- **Fix:** Root cause for BUG-044 to BUG-048: `resume/templates/resume/base_resume.html` stopped loading htmx and Alpine (7c1aac0 commented out the script tags), so the preview's hx-/Alpine controls fell back to plain links or did nothing. The preview now loads them from a new Vite entry, `frontend/src/resume_preview.js` (no CSS); the PDF render doesn't. For this bug, the button is now a plain submit with `name="preview" value="False" formtarget="_blank"` (no JS needed). Tests: `cold_apply/tests/test_views.py` (`ResumePreviewEditViewsTest`, `TailoredResumeViewTestCase`, browser test `test_preview_controls`).

## Changelog

- 2026-10-23 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** High · **Status:** Fixed (`fix/resume-preview`, b89bcf6; root cause 7c1aac0) · **Found:** 2026-10-23
