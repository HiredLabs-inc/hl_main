# BUG-034: Board keeps a moved card that no longer matches the filters

- **Status:** Fixed
- **Severity:** Low
- **Area:** pipeline
- **Reported:** 2026-10-20
- **Updated:** 2026-10-20
- **Related:** `fix/board-bugs`, b75ec38

## Symptoms

- **Problem:** a board move answers with the card and recounted columns, but doesn't redraw the board. If the moved card no longer matches the filters, it stays visible until the board refreshes. For example, with "Days in step over 14" set, a moved card's days reset to 0. The column count, recounted with the filters, then disagrees with the cards shown.

## Root Cause

- **Where:** `pipeline/actions.py` `_move_card` / `_card`; `frontend/src/board.js` (`htmx.onLoad` files the card under its new column)

## Fix

- **Fix idea:** in `_card`, check the card against `dashboard.page_filters(...)`, and leave it out of the response when it doesn't match (`board.js` then drops it), or fade it with a "Hidden by filters" note.
- **Fix:** `_card` checks the moved card against the same page filters the counts use. A card they now hide is left out of the answer, so it leaves the board, and the toast adds "The filters hide them now." (Undo still works; `boardUndo` redraws the board). A refusal for such a card shows its error as a toast. Tests: `pipeline/tests/test_board.py` `test_card_the_filters_now_hide_leaves_the_board`, `test_refused_card_the_filters_hide_shows_its_error`.

## Changelog

- 2026-10-20 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/board-bugs`, b75ec38) · **Found:** 2026-10-20, kanban board B2 (known when built)
