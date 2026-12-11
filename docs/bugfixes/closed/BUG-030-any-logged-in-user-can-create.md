# BUG-030: Any logged-in user can create shared reference data

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-19
- **Updated:** 2026-10-23
- **Related:** `fix/reference-data`, 4f703c5

## Symptoms

- **Problem:** any participant can add companies, titles, positions, concentrations and locations, and list all locations. This may be intended, because participants pick these values on their own forms. Confirm before restricting.

## Root Cause

- **Where:** `cold_apply/views.py` `OrganizationCreateView`, `TitleCreateView`, `PositionCreateView`, `ConcentrationCreateView`, `LocationCreateView`, `LocationDetailView`, `LocationListView` (all `LoginRequiredMixin`)

## Fix

- **Decision (2026-10-23):** participants creating these is intended (their Experience, Education and Job forms link to the create views). The fix gives everyone appropriate update and delete rights instead of making it staff-only.
- **Fix:** creating needs staff or a Participant record (`ParticipantOrStaffMixin`), and a value that already exists in any case is reused instead of added (Concentration collected exact duplicates before). New `created_by` on Organization, Position, Concentration and Location; older and imported rows have none, so only staff manage them. Shared pages under `cold_apply/reference/<kind>/` replace the location list and the staff-only update views: participants list what they added and can edit it while nobody else's records use it; staff list and edit everything. Delete (POST) is allowed only for unused rows, the creator's or any for staff. The resume foreign keys to these rows (Experience, Education, CertProjectActivity, Overview, WeightedBullet) are `PROTECT` instead of `CASCADE`, so one delete can no longer remove every participant's experience at a company. Rules: `cold_apply/reference.py`. Tests: `cold_apply/tests/test_reference_data.py`. Merging duplicates stays DES-003; prefilling from a resume is DES-009.

## Changelog

- 2026-10-19 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/reference-data`, 4f703c5) · **Found:** 2026-10-19, cold_apply staff redesign review
