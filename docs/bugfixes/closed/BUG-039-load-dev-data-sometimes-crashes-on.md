# BUG-039: `load_dev_data` sometimes crashes on a duplicate company name

- **Status:** Fixed
- **Severity:** Low
- **Area:** dev data
- **Reported:** 2026-10-21
- **Updated:** 2026-10-21
- **Related:** `fix/low-bugs-2`, 45b5c00

## Symptoms

- **Problem:** `python manage.py load_dev_data` failed with `IntegrityError: duplicate key value violates unique constraint "resume_organization_name_key"` (`Smith Inc`). Faker repeats company names, so the command fails at random partway through, like BUG-033.

## Root Cause

- **Where:** `cold_apply/management/commands/load_dev_data.py`, through the factories in `cold_apply/tests/factories.py`; `resume.Organization.name` is unique

## Fix

- **Fix idea:** use `django_get_or_create = ("name",)` on the organization factory, or `factory.Sequence` / `fake.unique.company()`.
- **Fix notes:** `OrganizationFactory` has `django_get_or_create = ("name",)`, so a repeated company name reuses the existing organization. Test: `cold_apply/tests/test_factories.py`.

## Changelog

- 2026-10-21 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs-2`, 45b5c00) · **Found:** 2026-10-21, BUG-037 browser check · **Suspected:** seen once, not reproduced
