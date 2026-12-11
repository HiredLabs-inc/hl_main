# BUG-038: AI text generation uses a retired Vertex model

- **Status:** Fixed
- **Severity:** Medium
- **Area:** cold_apply
- **Reported:** 2026-10-21
- **Updated:** 2026-10-23
- **Related:** `fix/medium-bugs-2`, e61356f

## Symptoms

- **Problem:** `generate_text` loads `TextGenerationModel.from_pretrained("text-bison@001")`. Google has retired the PaLM text models, so bullet rewriting and overview generation probably fail. It also `print`s every prompt and response.

## Root Cause

- **Where:** `cold_apply/text_generation.py` `generate_text()` (used by `cold_apply/views.py` and `cold_apply/forms.py`), and `cold_apply/management/commands/vertex.py`

## Fix

- **Fix idea:** move to a current model, ideally through the hlagents provider layer once it exists, so the provider can be switched in one place.
- **Fix notes:** `generate_text` calls Gemini on Vertex through `google-genai` (it replaces `google-cloud-aiplatform`; `google-auth` went to 2.59.1). The model is `settings.GEMINI_MODEL`, default `gemini-3.8-flash`, on the `global` endpoint (`GEMINI_LOCATION`). `gemini-2.5-flash` and every model tried in `us-west1` returned 404 for our projects. A failed or empty reply raises `TextGenerationError`. Bullet and overview creation show it as a form error, and bullet regeneration returns 502. Prompts are no longer printed. `python manage.py vertex` is a smoke test for the configured model, and it worked against both stage and prod projects on 2026-10-23. Moving this onto the hlagents provider layer is still DES-007.

## Changelog

- 2026-10-21 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/medium-bugs-2`, e61356f) · **Found:** 2026-10-21, reading code for the hlagents design (`docs/archive/DES-017-hlagents.md` on `feature/hlagents-01`) · **Suspected:** read from code, not reproduced
