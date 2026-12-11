# BUG-020: Flaky cold_apply test data: value too long for a 50-character column

- **Status:** Fixed
- **Severity:** Low
- **Area:** tests
- **Reported:** 2026-10-18
- **Updated:** 2026-10-18
- **Related:** `fix/low-bugs-2`, 45b5c00

## Symptoms

- **Problem:** `psycopg.errors.StringDataRightTruncation: value too long for type character varying(50)`. A Faker-generated value sometimes exceeds a `max_length=50` column, so the whole test class errors.

## Root Cause

- **Where:** `cold_apply/tests/test_access.py:32` (`JobFactory(participant=cls.owner)` in `setUpTestData`), factories in `cold_apply/tests/factories.py`

## Fix

- **Fix idea:** find the column with `\d` on the test tables after a failure, then cap that factory field, e.g. `factory.LazyFunction(lambda: fake.company()[:50])`.
- **Fix notes:** the column was `rates.Country.name`, the only factory-filled column Faker can overflow (checked every factory field against its model's limit). `JobFactory` → `LocationFactory` → `CountryFactory`, so this was BUG-033. Fixed with it. Test: `cold_apply/tests/test_factories.py`.

## Verification

- **Checked:** the only 50-character column in `cold_apply/models.py` is `Job.remote`, which the factory fills from a fixed list. The value probably comes from a SubFactory (Organization, Position or Location), or from a column whose database length differs from the model. Not tracked down.

## Changelog

- 2026-10-18 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs-2`, 45b5c00) · **Found:** 2026-10-18, full test run during signup redesign Step 7 · **Suspected:** seen once; the rerun passed (95 tests)
