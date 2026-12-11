# BUG-035: Board card can appear twice after "Show more"

- **Status:** Fixed
- **Severity:** Low
- **Area:** pipeline
- **Reported:** 2026-10-20
- **Updated:** 2026-10-20
- **Related:** `fix/board-bugs`, b75ec38

## Symptoms

- **Problem:** "Show more" pages a column by offset, oldest in step first. A card moved into a column whose later pages aren't loaded yet is added at the end of the loaded cards. It's also the newest in step, so the last "Show more" page returns it again, and the page then has two elements with the same id.

## Root Cause

- **Where:** `pipeline/dashboard.py` `board_column` (offset paging); `pipeline/views.py` `board_column_view`; `frontend/src/board.js`

## Fix

- **Fix idea:** send the ids of the cards already shown (or the last `step_entered_at` shown) with "Show more" and exclude them, or have `board.js` drop a loaded card whose id is already on the page.
- **Fix:** confirmed in a browser. "Show more" now pages after the last card shown (`after`/`after_pk`: its `step_entered_at` and pk; `pk` is the new final tiebreaker in `dashboard.filtered`) instead of by offset. That also fixes a skip found alongside: a loaded card moving off the step shifted the offset, so the next page missed a card. `board.js` drops a loaded card whose id is already on the page, since a card moved in is the newest in step and comes back on the last page. Tests: `test_board.py` `BigColumnTest` (`test_show_more_pages_after_the_last_card_shown` and others), `test_browser.py` `test_board_show_more_after_a_card_moves_in`.

## Changelog

- 2026-10-20 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/board-bugs`, b75ec38) · **Found:** 2026-10-20, kanban board B2 · **Suspected** when logged (read from code)
