# BUG-055: Boot camp form link test fails when the clock ticks over mid-test

- **Status:** Triaged · draft 1, 2026-12-23
- **Severity:** Low
- **Area:** tests (bootcamp)
- **Reported:** 2026-12-23
- **Updated:** 2026-12-23
- **Related:** Found in CI on PR #90, which only changes docs and didn't cause it

## Symptoms

`bootcamp.tests.test_forms.StaffActionsTest.test_email_link_sends_records_and_moves_on` occasionally fails, in CI or locally:

```
AssertionError: '/bootcamp/form/eyJyIjoxMX0:1xgQl0:…/' not found in '…/bootcamp/form/eyJyIjoxMX0:1xgQkz:…/…'
```

The emailed link works in the app. Only the test is wrong.

## Steps to Reproduce

1. In the test, patch `django.core.signing.time.time` so each call returns a later second.
2. Run the test. It fails every time.

## Expected vs Actual

- **Expected:** The test passes whenever it runs.
- **Actual:** It fails if the clock moves to the next second between sending the email and the check.

## Root Cause

`applicant_forms.make_token` signs the token with the current time, in whole seconds. The test makes a second token after the email is sent and expects it to equal the emailed one (`bootcamp/tests/test_forms.py:359`). The two match only if both were made in the same second. In the CI failure they were one second apart (`1xgQkz` and `1xgQl0`).

## Fix

In the test, take the token out of the email and check that `applicant_forms.read_token` returns this form request, not expired. This also checks that the emailed link works, which freezing the clock wouldn't.

No app code changes.

## Verification

Done while triaging, in a scratch copy with the clock moving on at every call:

- Unfixed: the test fails with the same error as CI.
- With the fix: the test passes, and so do the rest of the tests in `test_forms.py`.

## Changelog

- 2026-12-23 — Reported and triaged (draft 1).
