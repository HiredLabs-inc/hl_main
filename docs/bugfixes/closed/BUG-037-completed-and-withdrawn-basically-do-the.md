# BUG-037: "Completed" and "Withdrawn" basically do the same thing

- **Status:** Fixed
- **Severity:** Medium
- **Area:** pipeline
- **Reported:** 2026-10-21
- **Updated:** 2026-10-21
- **Related:** `fix/bug-037-enrollment-endings`, 6048766; merged into develop in 2fe518d and deployed to stage; reaches prod with the next release

## Symptoms

- **Problem:** When attempting to mark a recent graduate of the boot camp as "completed" expecting that to mark 
the participant as having completed the boot camp, the record marked that the participant had completed the flow, and 
they disappeared from the dashboard. The participant was found in under "people", but the "completed" record was never
tied to a boot camp cohort, and the record can no longer be changed.

## Root Cause

- **Where:** Anywhere a participant can be marked as "withdrawn" or "completed" in respect to a flow, in which they are enrolled

## Fix

- **Fix idea:** Add a way to mark a participant as having completed a service, which can be thought of as the last step 
in the boot camp or resume service flows - "graduation" for boot camp, something else for the other service. Enforce
a particular session to move someone into "completed". If they never complete boot camp, they should either be withdrawn
or added to the waitlist. Boot camp should only be "completed" if they did the course. There should also be a "dropped" 
phase for anyone who was an active student, but did not complete the course (to our knowledge). Also, the records must
be editable. Admins might make mistakes, and the current interface is too rigid, which will create very dirty data.
- **Fix:** Completed is only allowed from a flow's final step (`Step.completes_flow`; migration `pipeline/0004` adds Graduated for Boot Camp and a placeholder Service Complete for Resume & Job Search). New Dropped status. For Boot Camp, once their session has started they can be dropped or completed, not withdrawn; before that, only withdrawn (`userprofile/bootcamp.py` `status_rule`). Ended enrollments can be reopened, switch how they ended, and be given a session, including a past one. The dashboard only shows the endings that apply.
- **After the prod release:** on the Boot Camp tab, set Status to Completed and fix the graduate: Reopen → pick their cohort under "Past sessions" → move to Graduated → Complete. Find other Boot Camp enrollments completed without a cohort with `Enrollment.objects.filter(flow__slug="boot-camp", status="completed", bootcamp_seat__isnull=True)`. Check where the new Graduation phase sits on the prod board (it's added after the last Boot Camp phase) and reorder if needed.

## Changelog

- 2026-10-21 — Reported in the old bug log.
- 2026-12-11 — Moved from the old bug log to its own doc (DES-014). The entry's text is kept as it was; its original status line was:

  - **Severity:** Medium · **Status:** Fixed (`fix/bug-037-enrollment-endings`, 6048766; merged into develop in 2fe518d and deployed to stage; reaches prod with the next release) · **Found:** 2026-10-21, manual interaction in prod
