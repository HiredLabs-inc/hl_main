# BUG-052: Boot camp tests fail once their fake-clock logins expire

- **Status:** Fixed · agreed 2026-12-22
- **Severity:** Low
- **Area:** tests (bootcamp)
- **Reported:** 2026-12-22
- **Updated:** 2026-12-23
- **Related:** Found while reviewing PR #87, which didn't cause it. BUG-055 (other clock-dependent tests)
- **Commit:** a5d1904, merged into develop in 848faa0 (PR #89)
- **Release:** not yet released; the release after 4.1.0

## Symptoms

`bootcamp.tests.test_staff_pages.PauseTest.test_pause_and_resume` fails on every branch since 2026-12-17, 9 am Pacific:

```
AssertionError: 302 != 200 : Couldn't retrieve content: Response code was 302 (expected 200)
```

Pausing and resuming emails works in the app. Only the test is wrong.

## Steps to Reproduce

1. On any date after 2026-12-17, run `docker compose run --rm django python manage.py test --noinput bootcamp.tests.test_staff_pages.PauseTest`.

## Expected vs Actual

- **Expected:** The tests pass whatever the date.
- **Actual:** Four tests depend on the real date:

| Test | Fails from | Cause |
|---|---|---|
| `PauseTest.test_pause_and_resume` | 2026-12-17 | Expired login |
| `PartnerStatusTest.test_counts` | 2026-12-28 | Expired login |
| `ExportTest.test_commitment_responses_and_roster` | 2027-01-06 | Expired login |
| `StaffActionsTest.test_panel_and_person_page_show_forms` | When the 2027-01-12 session has started | Hard-coded session date |

## Root Cause

- **Expired login:** `StaffTestCase.clock()` (`bootcamp/tests/test_staff_pages.py`) logs staff in again at the fake time, so the session expires 14 days after that time. The three tests then make a request on the real clock. Once the real date passes the expiry, the request redirects to login. `test_pause_and_resume` last logs in at `START - 40 days` (2026-12-03).
- **Hard-coded session date:** the `test_forms.py` test withdraws someone on the real clock. `bootcamp/services.py` refuses that once their session, which starts 2027-01-12, has started.

## Fix

1. In `StaffTestCase.clock()`, log staff in again after the fake clock ends. This fixes all three login failures, where changing `test_pause_and_resume` alone would leave the other two to fail later.
2. In `test_panel_and_person_page_show_forms`, make the withdrawal under a fake time before the session starts.

No app code changes.

## Verification

Done while triaging, with Django's clock moved and the boot camp tests run:

- Unfixed: all pass as of 2026-12-16. The failures above appear as of 2026-12-22, 2026-12-29, 2027-01-07 and 2027-07-10.
- With step 1 in a scratch copy: all 173 pass as of 2026-12-22, 2026-12-29 and 2027-01-07. As of 2027-07-10 only the `test_forms.py` test fails.

With both steps in place:

- The boot camp tests pass as of 2026-12-22, 2026-12-29, 2027-01-07, 2027-01-13 and 2027-07-10.
- The full suite, `ruff format`, `ruff check`, the Django checks and the migrations check pass as of 2026-12-22. Other apps' tests haven't been run on later dates.

## Changelog

- 2026-12-22 — Reported and triaged (draft 1).
- 2026-12-22 — Agreed; fix underway.
- 2026-12-22 — Fixed in PR #89.
- 2026-12-23 — The other apps' tests were run on later dates for BUG-055. No date-related failures were left.
