# BUG-036: One-line card's preview shows behind its open Move menu

- **Status:** Fixed
- **Severity:** Low
- **Area:** pipeline
- **Reported:** 2026-10-20
- **Updated:** 2026-10-20
- **Related:** `fix/board-bugs`, b75ec38

## Symptoms

- **Problem:** in a column of more than 30 cards, opening Move on a one-line card puts focus inside the card, so the full-card preview also appears and sits under the menu. Nothing is broken, but it looks cluttered.

## Root Cause

- **Where:** `pipeline/templates/pipeline/partials/board_card.html` (compact card: preview shown with `group-hover` / `group-focus-within`); `board_move_menu.html`

## Fix

- **Fix idea:** hide the preview while that card's menu is open (e.g. a `data-menu-open` attribute on the card wrapper that the preview's classes check).
- **Fix:** CSS only. The preview has `[.group:has([aria-expanded=true])_&]:!hidden` (Tailwind 3.3 has no `has-*` variant), so it hides while the card's Move button is expanded. Test: `test_browser.py` `test_board_compact_card_preview_hides_while_its_menu_is_open`.

## Changelog

- 2026-10-20 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/board-bugs`, b75ec38) · **Found:** 2026-10-20, kanban board B2 browser check
