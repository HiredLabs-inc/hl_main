# BUG-033: `load_dev_data` sometimes crashes on a long country name

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-20
- **Updated:** 2026-10-20
- **Related:** `fix/low-bugs-2`, 45b5c00

## Symptoms

- **Problem:** `python manage.py load_dev_data` failed with `DataError: value too long for type character varying(50)` while creating participants. Faker has country names over 50 characters ("British Indian Ocean Territory (Chagos Archipelago)" is 51), so the command fails at random. The error was seen once; which field overflowed is inferred, not traced.

## Root Cause

- **Where:** `cold_apply/tests/factories.py` `CountryFactory` (`name = factory.Faker("country")`), used through `JobFactory` → `LocationFactory` by `cold_apply/management/commands/load_dev_data.py`; `rates/models.py` `Country.name` is `max_length=50`

## Fix

- **Fix idea:** truncate in the factory (`factory.LazyFunction(lambda: fake.country()[:50])`) or pick from a short fixed list.
- **Fix notes:** confirmed: of Faker's 245 en_US countries only "British Indian Ocean Territory (Chagos Archipelago)" (51) is too long, so each country failed about 1 time in 245, and `load_dev_data` (about 55 countries) about 1 run in 5. `CountryFactory` now truncates to `Country.name`'s `max_length`. Test: `cold_apply/tests/test_factories.py`.

## Changelog

- 2026-10-20 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs-2`, 45b5c00) · **Found:** 2026-10-20, kanban board B1 browser check
