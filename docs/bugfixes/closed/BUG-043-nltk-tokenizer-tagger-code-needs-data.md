# BUG-043: NLTK tokenizer/tagger code needs data the image doesn't include

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-23
- **Updated:** 2026-10-23
- **Related:** `fix/low-bugs-3`, 9be02a6; [BUG-051](BUG-051-nltk-cold-start-hang-on-stage.md)

## Symptoms

- **Problem:** these call `word_tokenize`, `pos_tag(tagset='universal')`, `wordnet` and `treebank`. The Dockerfile only bakes `stopwords` into `$NLTK_DATA`, so they would raise `LookupError` (`punkt`, `averaged_perceptron_tagger`, `universal_tagset`, …). No view reaches them today: `weigh()` and `analyze()` don't call them, and `composer.py` imports a `lang_processors` package that doesn't exist.

## Root Cause

- **Where:** `cold_apply/static/scripts/resume_writer/bullet_weighter.py:40` (`tagger`, `pos_finder`), `cold_apply/static/scripts/keyword_analyzer/analyzer.py` (`pos_tagger`, `word_tokenize`), `keyword_analyzer/composer.py`

## Fix

- **Fix idea:** delete the unused functions and `composer.py`, or add the corpora to the Dockerfile's `nltk.downloader` line. Never call `nltk.download()` at runtime (that caused hotfix-01).
- **Fix:** deleted the dead code instead of adding corpora: `keyword_analyzer/analyzer.py`, `composer.py`, `resume_writer/main.py` (never run; it used undefined names) and `vars.py`, plus every `bullet_weighter.py` function except `weigh()` and `hook_after_weighting()`. What's left needs only `stopwords` and `PorterStemmer`. Test: `cold_apply/tests/test_bullet_weighter.py`.

## Changelog

- 2026-10-23 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs-3`, 9be02a6) · **Found:** 2026-10-23, hotfix-01 (NLTK cold-start hang)
