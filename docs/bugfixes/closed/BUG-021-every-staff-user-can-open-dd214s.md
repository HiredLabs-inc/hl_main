# BUG-021: Every staff user can open DD214s

- **Status:** Fixed
- **Severity:** High
- **Area:** userprofile
- **Reported:** 2026-10-19
- **Updated:** 2026-10-19
- **Related:** `feature/cold-apply-staff-redesign`, 8adb309; merged into develop; deployed with the next release

## Symptoms

- **Problem:** anyone with `is_staff` can reach the veteran status page and open the DD214. Anyone with view or change permission on Profile in admin can do the same. DD214s should be limited to a small group of veteran-status reviewers.

## Root Cause

- **Where:** `userprofile/views.py` `update_veteran_status_view` (`@staff_required`, makes a signed URL for `profile.service_doc`); `userprofile/admin.py` `ProfileAdmin` and `VeteranProfileAdmin` (the default change form shows `service_doc` as a link, and GCS storage signs it for 24 h by default)

## Fix

- **Fix idea:** add a custom permission (e.g. `userprofile.review_veteran_status`), check it on the view and in the templates, and exclude or guard `service_doc` in both admin classes. Planned in `docs/archive/DES-016-cold-apply-staff-redesign.md` §5.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** High · **Status:** Fixed (`feature/cold-apply-staff-redesign`, 8adb309; merged into develop; deployed with the next release) · **Found:** 2026-10-19, cold_apply staff redesign review
