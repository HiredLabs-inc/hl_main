# BUG-011: Dead or broken code in cold_apply

- **Status:** Fixed
- **Severity:** Low
- **Area:** cold_apply
- **Reported:** 2026-10-16
- **Updated:** 2026-10-16
- **Related:** `fix/low-bugs`, f7f0e90; merged into `feature/signup-login-redesign`

## Root Cause

- **Where:** `cold_apply/views.py`
  - `ConfigureTailoredResumeView`: not routed, and uses `self.kwargs[""]`.
  - `create_interaction`: not routed.
  - `ParticipantDetailView.get_form_class`: unreachable lines after `return`.
  - `OrganizationUpdateView` / `TitleUpdateView` / `ExperienceUpdateView.form_valid`: unreachable `else: print(form.errors)`.
  - `ParticipantDetailView.form_valid`: returns `None` for any form other than `NewJobSelectionForm`.

## Fix

- **Fix idea:** delete the dead code; return a response in every branch.

## Changelog

- 2026-10-16 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Low · **Status:** Fixed (`fix/low-bugs`, f7f0e90; merged into `feature/signup-login-redesign`) · **Found:** 2026-10-16
