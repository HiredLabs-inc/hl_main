# BUG-042: Release-notes links show to staff who can't open them

- **Status:** Fixed
- **Severity:** Low
- **Area:** staff UI
- **Reported:** 2026-10-22
- **Updated:** 2026-10-22
- **Related:** `feature/volunteer-logins`, fa7c027; merged into develop in 3f7c025; reaches stage and prod with the next deploys

## Symptoms

- **Problem:** the Tools menu shows "Release notes: …" links to every `is_staff` user. The release views need `releases` app permissions since BUG-002, so staff without them get a 403.

## Root Cause

- **Where:** `templates/staff_base.html:34-37`

## Fix

- **Fix:** the links are under `{% if perms.releases %}`, like World Rates, as part of the permission-based staff nav (`docs/archive/DES-005-volunteer-logins.md` §3.7). Test: `userprofile/tests/test_volunteers.py` `test_release_notes_follow_the_permission`.

## Changelog

- 2026-10-22 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`feature/volunteer-logins`, fa7c027; merged into develop in 3f7c025; reaches stage and prod with the next deploys) · **Found:** 2026-10-22, DES-005 code survey
