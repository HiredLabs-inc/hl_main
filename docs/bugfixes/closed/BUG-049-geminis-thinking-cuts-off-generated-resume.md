# BUG-049: Gemini's thinking cuts off generated resume text

- **Status:** Fixed
- **Severity:** Medium
- **Area:** cold_apply
- **Reported:** 2026-10-23
- **Updated:** 2026-10-23
- **Related:** `feature/idea-007-resume`

## Symptoms

- **Problem:** `gemini-3.8-flash` often thinks anyway: 650–950 thinking tokens on calls that return 35–130 tokens of text, in about half the calls tried on `hl-main-stage`. Thinking counts against `max_output_tokens`, so some replies stopped at the limit (`finish_reason` MAX_TOKENS). One bullet list came back as `["Diagnosed and repaired … in demanding`, and one rewrite failed. Develop saves such a cut-off reply as the bullet text, because it only checks for empty text. `thinking_level` doesn't help: MINIMAL is refused (400), and LOW still thinks and took about 30 s.

## Root Cause

- **Where:** `cold_apply/text_generation.py` `generate_text()` on develop (BUG-038's Gemini call): `max_output_tokens=1024` with `ThinkingConfig(thinking_budget=0)`

## Fix

- **Fix:** the hlagents tasks (DES-007) seed `max_output_tokens: 8192`, which leaves room for the thinking, and `GeminiProvider` raises `ProviderError` when a reply's finish reason isn't STOP, so a cut-off reply shows the failure message instead of being saved. Thinking is billed as output, so `GeminiProvider` adds `thoughts_token_count` to the output tokens for the cost estimate.

## Changelog

- 2026-10-23 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`feature/idea-007-resume`) · **Found:** 2026-10-23, DES-007 end-to-end check (`docs/archive/DES-007-ai-tasks.md`)
