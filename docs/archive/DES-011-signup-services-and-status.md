# DES-011: Signup: services and self-identified status

- **Status:** Done · agreed 2026-11-30 (recorded in DES-014)
- **Area:** accounts
- **Created:** 2026-11-19
- **Updated:** 2026-12-04
- **Related:** formerly IDEA-011
- **Commit:** 7de3ce6 (PR #54)
- **Release:** 4.0.0

Branch `feature/idea-011-signup-services` (from `develop`), merged into develop in 7de3ce6 (PR #54) on 2026-11-30.

> **Status:** drafted 2026-11-19, revised 2026-11-30, and agreed (§5 and §7 record the decisions). S1–S4 merged into develop in 7de3ce6 (PR #54) on 2026-11-30 and released in 4.0.0 (§8). Done.

## 1. Context
Two changes to signup and the participant record:

1. **Services.** An applicant explicitly opts in to each service they want: "Resume & job search" and/or "Coding boot camp". Nothing is pre-ticked.
2. **Self-identified status.** We're opening services to formerly incarcerated people, so applicants say whether they are "Veteran", "Formerly incarcerated" or "Both" at signup. Each status has a verification step for staff. Veterans keep the DD214 upload. Formerly incarcerated applicants don't upload anything, and their verification is a manual button with no document to review.

**What already exists:**
- **Signup is one page.** `userprofile/views.py` `onboarding_view` renders `ProfileForm` (`userprofile/forms.py`) in `userprofile/onboarding.html`. On submit it calls `Profile.handle_onboard_complete()`, which calls `intake.start_intake(user, is_veteran=...)`. The veteran, service-package and upload templates (`onboarding_veteran_profile.html`, `onboarding_upload_service_doc.html`, `onboarding_service_package.html`, `onboarding_upload_resume.html`) are not routed by any URL. They are legacy.
- **There is no veteran yes/no radio on signup today.** `ProfileForm` doesn't include `is_veteran`. The only yes/no radio on the form is `bootcamp` ("Are you interested in a free coding bootcamp?"), which is a `RadioSelect` with Yes/No. A veteran yes/no field was removed from the form in `77d6d61` (its `clean_is_veteran` is commented out). So the status choice is a new three-option control, using the existing `ButtonRadioSelectWidget`, not a repurposed field.
- **`is_veteran` is never set at signup.** It is nullable with default `True`. So every new signup is treated as a veteran and goes through the veteran review step. This design fixes that as part of S2.
- **Service doc is required at signup for everyone.** `Profile.service_doc` has no `blank=True`, so the model form requires it. Branch, military specialty, years and rank are required the same way.
- **Coding boot camp interest already exists** as `Profile.bootcamp`. It shows as "Boot camp interest" on the person panel (`pipeline/templates/pipeline/partials/person_panel.html`) and the person page.
- **Conditional display already exists in the frontend.** Templates use Alpine (`x-data`, `x-show`), and `components/form_input.html` renders each field. The form loops over fields, so a block can be shown or hidden around specific fields.
- **Flows.** `pipeline` has Intake, Resume & Job Search (`resume-job-search`), Boot Camp (`boot-camp`) and Nurture. Intake has the steps Verify Veteran Status (gated by `userprofile.review_veteran_status`), then Triage. `pipeline.services.complete_triage` enrolls the person in the flows staff pick, then ends Intake.
- **Veteran verification is manual.** A reviewer opens `update_veteran_status_view` (`userprofile/views.py`), opens the DD214 through `service_doc_view`, and clicks "Verified, move to …", which calls `intake.verify_and_advance`. The VA API helper `userprofile/va_api.py` `confirm_veteran_status` is not called from any view.
- **Participant record.** The staff person page is `userprofile/templates/userprofile/people/person.html`, with a veteran status section and a "Boot camp interest" line. The people table is `people_table.html`.

## 2. Goals
- The signup form asks for status (one of three options, required) and services (each one a separate opt-in checkbox, with at least one ticked).
- Veterans, including those who are also formerly incarcerated, upload a service doc and pass the veteran review exactly as today.
- Formerly incarcerated applicants see no document section and are not asked to upload anything at signup. They pass a manual verification button that a staff reviewer clicks.
- Applicants who are both go through both verifications, in order, then to triage.
- Triage starts with the services the applicant chose already ticked. Staff can change them.
- The person page shows both answers and the verification state.

**Not goals:** a document upload or any stored record of the details of someone's criminal history. Automatic checks of any kind. Changing the veteran verification itself. Auto-enrolling people in flows (the verification and triage still decide that). Changing the Nurture flow (DES-006). Changing what a formerly incarcerated person can see in the portal (DES-004).

## 3. Design

### 3.1 Data (`userprofile.Profile`)
| Field | Type | Notes |
|---|---|---|
| `is_veteran` | existing, nullable | set from the status choice at signup |
| `is_formerly_incarcerated` | Boolean, default False | set from the status choice at signup |
| `formerly_incarcerated_verified` | Boolean, default False | set by a reviewer, like `veteran_verified` |
| `wants_resume_job_search` | Boolean, default False | set from the services checkbox |
| `wants_boot_camp` | Boolean, default False | replaces `bootcamp`. Migration copies `bootcamp` into it, then `bootcamp` is removed |

Status is stored as two booleans, so "Both" is two Trues and nothing needs a combined value. Mapping:
- Veteran: `is_veteran=True`, `is_formerly_incarcerated=False`.
- Formerly incarcerated: `is_veteran=False`, `is_formerly_incarcerated=True`.
- Both: both True.

Services are two independent booleans, each set by its own checkbox. Ticking both is "both". No combined value is stored.

**Permission.** A new `userprofile.review_formerly_incarcerated_status`, added to the existing veteran reviewers group in a migration. It does not grant DD214 access. It is separate so it can be granted on its own later (§7).

### 3.2 Signup form (`ProfileForm`)

**Layout, top to bottom** (one page, as today):

```
Name, city, state, phone, LinkedIn, training, skills, job links, work preferences   (unchanged)

How do you identify?                                  [required]
  ( Veteran )  ( Formerly incarcerated )  ( Both )

What do you want help with?                            [at least one]
  [ ] Resume & job search   Build a resume, find job posts, get interview practice.
  [ ] Coding boot camp      Free coding training. Tell us if you're interested.

--- shown only when status is Veteran or Both ---
Service details: branch, military specialty, years of service, rank at separation
DD214 or other service documentation (upload)        [required in this section]
--------------------------------------------------

Resume (upload, optional)                             (unchanged, for everyone)

[ Submit ]
```

Notes on the layout:
- The status radio is the first choice, because it decides whether the veteran section appears. The service checkboxes come next, so the page reads "who you are, then what you want".
- The service checkboxes are unchecked on load. Each one is an explicit opt-in. Neither is pre-ticked, and neither is implied by the status.
- The Veteran section is shown with Alpine (`x-show="status === 'veteran' || status === 'both'"`). Its inputs are disabled while hidden, so a hidden field is never submitted. Hiding is a display choice only. The server decides what is saved.
- For a formerly incarcerated (non-veteran) applicant, the page has no file input for DD214 at all.
- The status radio changes the page at once (no submit needed). If a veteran answer is changed to "Formerly incarcerated" after entering veteran details, the section hides and its values are discarded on save (see server rules).

**Server rules (`ProfileForm.clean`).** The client-side hiding is not trusted. The form enforces:
- `status` is required and is one of the three options. It maps to `is_veteran` and `is_formerly_incarcerated` per §3.1.
- If status includes veteran: `service_branch`, `military_specialiaty`, `years_of_service`, `rank_at_separation` and `service_doc` are required, as today. A save without a DD214 is rejected.
- If status does not include veteran: those five fields are cleared on save and `service_doc` is never read from the request, so nothing is stored for a non-veteran. At signup nothing exists yet to delete. On the profile update page, see §7.
- `resume` stays as it is for everyone.
- At least one of the two service checkboxes must be ticked. A save with neither is rejected with a message such as "Choose at least one service." (proposed, see §7).
- `bootcamp` is removed from the form and replaced by the `wants_boot_camp` checkbox.
- Each error appears next to the field it concerns. The veteran section's errors show only when that section is visible.

`profile_update_view` uses the same `ProfileForm`, so the same rules apply there. Changing answers after onboarding is an open question (§7).

**Copy (agreed):**
- Status heading: "How do you identify?" Options: "Veteran", "Formerly incarcerated", "Both".
- Services heading: "What do you want help with?" Two checkboxes: "Resume & job search", "Coding boot camp". Ticking both is "both"; no third option.
- No upload text is shown to a formerly incarcerated applicant. The DD214 label keeps its existing text ("DD214 or other service documentation REDACT SSN BEFORE UPLOADING") and appears only in the veteran section.

### 3.3 Intake routing (`userprofile/intake.py`)
The Intake Applicants phase becomes:
1. **Verify Veteran Status**: `applies_to="veteran"`, permission `review_veteran_status` (as today).
2. **Verify Formerly Incarcerated Status**: `applies_to="formerly_incarcerated"`, permission `review_formerly_incarcerated_status`. New step, placed before Triage.
3. **Triage** (as today).

`Step.applies_to` is a new blank-by-default CharField on `pipeline.Step`. Blank means everyone. The app that owns the step interprets the key, and pipeline doesn't need to know about profiles. In `intake.py`, a map from key to predicate: `"veteran"` → `is_veteran is not False`, `"formerly_incarcerated"` → `is_formerly_incarcerated`.

- `start_intake` enters the person at the first step that applies to them. It replaces the single-step skip it has today.
- `verify_and_advance(profile, actor, kind)` sets the matching verified flag (`veteran_verified` or `formerly_incarcerated_verified`), then moves to the next step that applies, or to Triage if there is none. It returns the enrollment, or None if the person isn't waiting on that step.
- `awaiting_verification(user, kind)` replaces `awaiting_veteran_review`.
- Existing Intake enrollments are unchanged. People already past the veteran step, or in Triage, aren't moved. Nobody has `is_formerly_incarcerated` set until they sign up under the new form.

### 3.4 Staff verification (`update_veteran_status_view` and person page)
- The existing veteran review page gets a second section, **Formerly incarcerated**, with its own button, "Verified, move to …". The button shows only when the person is waiting on that step, and only for users with `review_formerly_incarcerated_status`.
- The section shows the current status and no document. It has no DD214 link and no signed URL.
- A `status_reviewer_required` decorator in `userprofile/guards.py` guards the new POST, next to `veteran_reviewer_required`.
- The veteran section is unchanged, including the DD214 link and `service_doc_view`.

### 3.5 Triage and the participant record
- **Auto-enroll.** When the last verification that applies to the person has passed, they are enrolled (no assignee) in each service they opted into, using `wants_resume_job_search` and `wants_boot_camp`. Intake then moves to Triage.
- **Triage** only assigns a staff member to the person (and optionally enrolls in other flows, with none pre-ticked). It completes Intake, as now.
- **Adding a service** later from the profile page enrolls the person if they're verified. **Removing one** does not end an enrollment; staff do that.
- The person page (`people/person.html`) shows a **Services** line (what they asked for, and what they're enrolled in) and a **Formerly incarcerated** line next to the veteran section. Its verified state is shown the same way as the veteran one.
- The "Boot camp interest" line becomes "Coding boot camp" from `wants_boot_camp`. The person panel is updated to match.
- The people table doesn't show the formerly incarcerated status. It is visible on the person page only.
- Staff badges: three identifying badges (veteran, formerly incarcerated, both), using short labels or symbols. They replace "Not a veteran".
- **Side effect to check:** a formerly incarcerated non-veteran gets `is_veteran=False`, which today drives the "Not a veteran" badge in `person_panel.html`, `board_card_body.html`, `enrollment_row.html`, `people/veteran_badge.html` and `participant_detail.html`. That label is accurate for the veteran question, but it may read oddly next to "Formerly incarcerated" (see §7).

### 3.6 Privacy
- The formerly incarcerated answer is sensitive. It is stored as a boolean only. No document, no details, and no free text.
- It is not used in emails, in logs, or in the people table.
- The timeline entry for the verification records the step name, like the veteran step does. The step name is "Verify Formerly Incarcerated Status", which staff with the person page can see.
- The public site and any participant-facing pages don't show it.
- The signup form does not send the status to any third party. The Turnstile check sends only the usual client data.

## 4. Stages (one branch, `feature/idea-011-signup-services`)
- **S1: Data and routing setup.** The §3.1 fields and migration (copy `bootcamp` into `wants_boot_camp`, then remove `bootcamp`), the new permission and group grant, `Step.applies_to` in pipeline, and the new Intake step before Triage. Tests: migration copies the flag; the new step exists before Triage and has the permission.
- **S2: Signup form.** The status radio, the two service checkboxes, the conditional veteran section, the server rules in §3.2, `bootcamp` removed. Tests: each status with each valid service choice (3 × 3 = 9 combinations, including "Both" for services); a formerly incarcerated applicant saves with no DD214 and no upload field in the rendered form; a veteran without a DD214 is rejected as today; "both" status saves both booleans; a hidden veteran section's values are cleared when status is formerly incarcerated; neither service ticked is rejected for each status (3 cases); status is required.
- **S3: Intake routing and verification.** `start_intake`, `verify_and_advance(kind)`, `awaiting_verification`, auto-enroll, the staff section and POST in §3.4. Tests: veteran-only goes veteran step → Triage; formerly incarcerated goes straight to the FI step → Triage with no document; both go through both steps in order; a reviewer without the new permission gets 403; a button press when not waiting does nothing and says so.
- **S4: Triage and person page.** Auto-enroll on the last verification, triage as assignment, the person page sections, the boot camp label change, the three badges. Tests: auto-enroll creates the right enrollments once; triage assigns and completes Intake; person page shows both answers; formerly incarcerated status is absent from the people table.
- **S5: Check and merge.** Sign up as each of the 3 statuses on stage, walk each through Intake and triage, confirm no service doc is requested of a formerly incarcerated applicant, then merge into develop.

Each stage ends with passing tests and can be merged into develop on its own, except that S2 must follow S1 and S3 must follow S1.

## 5. Decisions
1. **Status is a three-option button radio; services are two opt-in checkboxes.** Status is exclusive, so a radio fits. Services are independent, so each gets its own explicit checkbox, unticked by default. Both are stored as booleans, so "both" needs no special case.
2. **Services auto-enroll after the last verification.** Triage assigns staff rather than choosing flows (§3.5, §7).
3. **Formerly incarcerated verification is a separate Intake step, after the veteran step.** Both kinds of status can apply, so each has its own step and button. Each step appears only for people who have that status.
4. **A separate permission for formerly incarcerated review.** It is granted to the same staff group, so today's reviewers can do both. It doesn't grant DD214 access, so the two can be split later.
5. **`bootcamp` is replaced by `wants_boot_camp`.** The existing answer carries over, so no one loses their boot camp interest.
6. **The DD214 and veteran fields are required only for veterans, and hidden for everyone else.** The section is driven by the status choice, both on screen and on the server. The veteran verification process is unchanged.
7. **`is_veteran` is set from the status question at signup.** This closes the gap in §1, where every signup is treated as a veteran.
8. **At least one service must be ticked, and there is no "neither" status for participants.** Staff and volunteers aren't participants and don't use this form (§7).

## 6. Verification
- `python manage.py test userprofile pipeline` passes, including new tests for each stage in §4.
- Rendered signup page for a formerly incarcerated applicant contains no `service_doc` input and no DD214 wording in the veteran section.
- On stage, with test accounts and the veteran reviewer and formerly incarcerated reviewer roles: go through all three statuses end to end, and check each person's Intake timeline and triage pre-ticks.
- Confirm a formerly incarcerated applicant can't reach a DD214 or the service doc URL (`service_doc_view` returns 404 with no doc).
- Confirm a reviewer with only `review_veteran_status` can't press the formerly incarcerated button.
- Migration on a copy of prod data: count `bootcamp=True` before and `wants_boot_camp=True` after, and check they match.
- Check the signup page at phone width (no horizontal scroll, radio and checkbox targets easy to tap) and with JavaScript off. With JavaScript off, the veteran section should still show, and the server rules still apply.

## 7. Open items
- **Is "neither" a valid status?** The brief lists three options and no "neither". This design requires one of them. A staff-created record can still be neither, through the existing non-veteran path.
**Decided:** No, there should not be a "neither" path. Participants must be either a veteran, formerly incarcerated, or both. Volunteers and staff can be "neither", but they shouldn't have participant profiles unless they fit the approved categories (veteran, formerly incarcerated)
- **Should an applicant be allowed to tick no services?** Proposal 8 requires at least one. If someone signs up only to get verified for another reason, they would be blocked. Confirm.
**Decided:** No, there is no reason to signup for no services. If they don't want either service, they shouldn't sign up.
- **Is there a veteran yes/no radio on a deployed signup?** The develop branch has none (§1). If you're seeing one on stage or prod, tell me where it is, because it would change how the status control is built.
**Decided:** No, that was faulty recollection
- **Can people change their answers after signup?** Services: yes, I'd suggest, from the profile update page. Status: changing after verification should need staff, since the verified flag is what counts. Which? Also: if a profile update changes status from "Veteran" to "Formerly incarcerated", should the stored DD214 be deleted, or kept and hidden?
**Decided:** Changes can be made to services, but not identificaiton. If someone wants to make a change in how they identify, they can reach out to staff via email or some other means not through the website.
- **Should services auto-enroll after verification instead of pre-ticking triage?** Proposal 2 pre-ticks. Auto-enroll is faster but skips staff review of who joins.
**Decided:** Autoenroll in services is fine. Triage is not necessary accept for assignment to staff.
- **Who should review formerly incarcerated status?** Proposal 4 grants the new permission to the same group for now. Should a separate group be used?
**Decided:** Same group of program admins can check all identification claims.
- **Who can see the formerly incarcerated answer on the person page?** Proposal: any staff member, with only the reviewer permission allowing the verify button. Or restrict the view too?
**Decided:** Any staff member should see the status; only reviewers should see the verification button.
- **"Not a veteran" badge.** A formerly incarcerated non-veteran will show "Not a veteran" on staff views (§3.5). Should that badge read differently, or be hidden when the person is formerly incarcerated?
**Decided:** The "Not a veteran" badge is irrelevant, so it can be changed. There should be three identifying badges: veteran, formerly incarcerated, both. The don't have to be a full phrase - it can be symbols, or abbreviations.
- **Wording.** Status labels are "Veteran", "Formerly incarcerated", "Both". Service labels are "Resume & job search" and "Coding boot camp". The step title is "Verify Formerly Incarcerated Status". The heading copy in §3.2 is a proposal. Confirm the wording before S2.
**Decided:** Labels as in §3.2.
- **Existing `bootcamp` data.** Counts of current `bootcamp=True` and of existing profiles with `is_veteran` set to True by default aren't known from the repo. Check on prod before S1 so the migration note is accurate.
**Decided:** There are currently 3 active participants with `is_veteran` and `bootcamp=True` in prod.

## 8. What was built
All four build stages are on `feature/idea-011-signup-services`, merged into develop in 7de3ce6 (PR #54) on 2026-11-30 and released in 4.0.0.
- **S1 (6adfabb):** the §3.1 fields, the `review_formerly_incarcerated_status` permission (granted to Veteran reviewers), the migrations that copy `bootcamp` into `wants_boot_camp` and then remove `bootcamp`, `Step.applies_to` (blank or NULL means everyone), and the *Verify Formerly Incarcerated Status* Intake step between veteran review and Triage. `intake.py` routes by `applies_to`.
- **S2 (f2a2554):** the status radio and service checkboxes, with the §3.2 rules. `is_veteran` is set from the status at signup. Signup and profile update share one partial, and the update page can't change status.
- **S3 (7f0638a):** `verify_and_advance(profile, actor, kind)`, auto-enroll after the last verification (or at signup when none applies), and `formerly_incarcerated_verify_view`. Adding a service on the profile page enrolls a verified person, and removing one ends nothing. Also fixed along the way: profile update now passes `request.FILES`, so uploads on that page are saved (before, they were silently dropped).
- **S4 (6eba679):** `complete_triage(..., assignee)` with a required *Assign to* and optional extra flows, the status badges partial (Vet + FI, FI, verification states) in place of "Not a veteran", and the person page's *Services asked for* and *Enrolled in*.
- **S5:** the release went out in 4.0.0. The repo doesn't record the stage walk-through.

**Follow-up copy (after the merge):** registration confirmation (87babe8), homepage (7d229f9, PR #56), and Services, About and Impact (ad76e87, PR #57) now name formerly incarcerated people. The Services page's formerly incarcerated criteria are still a placeholder until they're set with community feedback, and the Impact stats still count only veterans.

## Backlog entry

Moved here from `backlog.md` (DES-014), as it was:

- **Status:** Done (`feature/idea-011-signup-services`, S1–S4, merged into develop in 7de3ce6, PR #54, on 2026-11-30) · **Area:** accounts · **Source:** Jeff's request (2026-11-19); opening services to formerly incarcerated people
- **Plan:** `docs/archive/DES-011-signup-services-and-status.md` (agreed 2026-11-30; §8 records what was built).
- **What:** at signup, applicants opt in to each service they want (separate checkboxes for Resume & job search and Coding boot camp, none pre-ticked) and pick a status (Veteran, Formerly incarcerated, or Both). The document section appears only for veteran status. Veterans keep the DD214 upload and veteran review unchanged. Formerly incarcerated applicants have no upload, and staff verify them with a button on the person page. Services auto-enroll after the last verification, and triage assigns a staff member.
- **Notes:** `Profile.bootcamp` was replaced by `wants_boot_camp`, and `is_veteran` is now set from the status at signup. Adds the `review_formerly_incarcerated_status` permission and `Step.applies_to`. Formerly incarcerated status is a boolean, shown on the person page and never in the people table. Public copy followed in PRs #56 and #57. The Services page's formerly incarcerated criteria are still a placeholder.
- **Commit** 7de3ce6
- **Release** 4.0.0
