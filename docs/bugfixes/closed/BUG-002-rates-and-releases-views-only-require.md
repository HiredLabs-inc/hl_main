# BUG-002: rates and releases views only require login

- **Status:** Fixed
- **Severity:** Medium
- **Area:** rates, releases
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/bug-002-app-perms`, 16699d6; merged into `feature/signup-login-redesign`

## Symptoms

- **Problem:** any logged-in user can use these, including an unverified self-signup. The "World Rates" nav link is hidden by `perms.rates` in `templates/base_app.html:63`, but the views don't check that permission.

## Root Cause

- **Where:** `rates/views.py` (`RateRequestListView`, `RecommendationCreateView`, `world_rates`); `releases/views.py` (all views, including `AppCreateView` and `ReleaseCreateView`)

## Fix

- **Fix idea:** decide who should use each view. Then apply `StaffRequiredMixin` (`userprofile/guards.py`) or `PermissionRequiredMixin` to match the nav.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/bug-002-app-perms`, 16699d6; merged into `feature/signup-login-redesign`). Views now need app permissions, matching the nav: `perms.rates` / `perms.releases`. This replaces the staff-only fix in 6d34490 · **Found:** 2026-10-16
