# BUG-055: Tests that fail depending on the clock or the machine's speed

- **Status:** Fixed · agreed 2026-12-23
- **Severity:** Low
- **Area:** tests (bootcamp, hlagents)
- **Reported:** 2026-12-23
- **Updated:** 2026-12-23
- **Related:** BUG-052 (tests that failed after certain dates). Found in CI on PR #90, which didn't cause it
- **Commit:** 42f7f7a, merged into develop in 5ccb7b3 (PR #91)
- **Release:** not yet released; the release after 4.1.0

## Symptoms

`bootcamp.tests.test_forms.StaffActionsTest.test_email_link_sends_records_and_moves_on` occasionally fails, in CI or locally, on any branch:

```
AssertionError: '/bootcamp/form/eyJyIjoxMX0:1xgQl0:…/' not found in '…/bootcamp/form/eyJyIjoxMX0:1xgQkz:…/…'
```

This is the second bug of this kind after BUG-052, so the whole suite was checked for tests that depend on the real clock. Five need fixing:

| # | Test | Fails when |
|---|---|---|
| 1 | `bootcamp` `test_forms.StaffActionsTest.test_email_link_sends_records_and_moves_on` | The clock reaches the next second mid-test (seen in CI) |
| 2 | `bootcamp` `test_partners.RecipientTest.test_the_email` | Same |
| 3 | `hlagents` `test_run_limits.CallWithLimitTest.test_raises_at_the_limit_without_waiting_for_the_call` | The machine stalls for about 0.4 s |
| 4 | `hlagents` `test_run_limits.TimeLimitTest.test_a_slow_call_fails_the_run_and_it_can_take_a_follow_up` | The machine stalls for about 0.9 s |
| 5 | `hlagents` `test_run_limits.TimeLimitTest.test_the_call_limit_is_the_time_left_in_the_run` | The machine stalls for about 1 s |

Only the first has been seen failing. The app works; only the tests are wrong.

## Steps to Reproduce

- **1 and 2:** patch signing's clock so each call returns a later second. They fail every time.
- **3 to 5:** add a pause of just over a second after the call starts (3, 4) and at each read of `time.monotonic` (5). They fail every time.

## Expected vs Actual

- **Expected:** The tests pass whenever they run, however slow the machine.
- **Actual:** They pass only if the test finishes certain steps in time.

## Root Cause

- **1 and 2:** emailed links are signed with the current time, in whole seconds. The tests make a second link after the email is sent and expect the same one (`bootcamp/tests/test_forms.py:359`, `bootcamp/tests/test_partners.py:144`). They match only if both were made in the same second. The fake clock in `test_partners.py` doesn't help: it replaces `timezone.now`, and signing uses `time.time`.
- **3 to 5:** the tests measure real elapsed time, or race a 1-second sleep against a 0.1-second limit.

BUG-052 fixed the tests known to break on later dates, but ran only the boot camp tests on those dates, and didn't look for other ways of depending on the clock.

## Fix

- **1 and 2:** take the link out of the email and read its token back (`applicant_forms.read_token`, `partners.read_unsubscribe_token`). This also checks that the emailed link works.
- **3 and 4:** replace the sleep with a call that doesn't end until the test is over, so the limit always comes first.
- **5:** hold `time.monotonic` still, and expect exactly the 30 seconds left.

No app code changes.

## Verification

Done while triaging, in a scratch copy. The suite has 886 tests.

**Finding the affected tests** (code before the fix, whole suite each time):

- With every read of Django's clock and every signature at least a second after the last: only 1 and 2 fail.
- The same, with each test crossing midnight, Pacific and UTC: only 1 and 2.
- The same, on 12 later dates from 2026-12-29 to 2030-06-15, including New Year, both 2027 daylight saving changes, a leap day, and dates before, between and after the test sessions: only 1 and 2. (`FixtureTest.test_shared_password_and_no_staff` failed there too, because the check used a faster password hasher. It passes with the normal one.)
- With BUG-052's fix taken out, the same check finds all four of its failures, on the dates listed there.
- 3 to 5 came from reading every test that sleeps, waits or measures elapsed time. The browser tests don't depend on speed in this way, and pass on half a CPU.

**With all five fixes:**

- 1 and 2 pass with the jumping clock, and 3 to 5 pass with the pauses added.
- The whole suite passes normally, with the jumping clock, and with the jumping clock on 2027-01-12, the day the test session starts.
- `ruff format` and `ruff check` pass on the changed tests.

## Changelog

- 2026-12-23 — Reported and triaged (draft 1).
- 2026-12-23 — Draft 2: checked the whole suite at Jeff's request; three more tests added.
- 2026-12-23 — Agreed; fix underway.
- 2026-12-23 — Fixed in PR #91.
