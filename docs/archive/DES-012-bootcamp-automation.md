# DES-012: Boot Camp Automation

- **Status:** Done · agreed 2026-12-11 (draft 2, 2026-12-04; recorded in DES-014)
- **Area:** bootcamp
- **Created:** 2026-12-03
- **Updated:** 2026-12-15
- **Related:** formerly IDEA-012
- **Commit:** ff93c47 (PR #71; BA1–BA6 in PRs #62 and #66–#70)
- **Release:** 4.1.0

Branch `feature/idea-012-bootcamp-automation` (from `develop`). BA1 (foundations) and BA2 (forms) built, 2026-12-04; BA3 (applicant emails) and BA4 (partner outreach) built, 2026-12-08; BA5 (staff pages) built, 2026-12-09; BA6 (infra) built, 2026-12-09. Live since 4.1.0.

> **Status:** draft 2, 2026-12-04. It folds in Jeff's answers to draft 1's open items, his comment on the commitment form, and two additions: partner outreach and test fixtures (all in 7baf73b). §5.1 records what Jeff decided. §5.2 lists proposals that still need his agreement, and §7 has the few open items left. §8 lists what changed from draft 1.

## 1. Context
DES-012: "fully automate the coding boot camp confirmation process." Today staff run each cohort by hand, outside the site. They write to community partners, send the commitment form, the pre- and post-course surveys and every applicant email from Google Docs, Sheets, Forms and Gmail. Responses live in Sheets, not on the person's record, so a form submitted from a different email address has to be matched up by hand.

**A cohort today**, from Jeff (2026-12-04):
1. Staff set a start date. They create a `BootCampSession` in Django admin.
2. Staff check the community partners list. The list is kept up to date by hand, in a spreadsheet.
3. Staff email all partners to announce the start date, always with a PDF flyer attached.
4. Staff send partners two reminders, two weeks and one week before the start.
5. Applicants sign up on the site, and the applicant process in this design begins.

The current form questions and email texts are in `docs/reference/boot-camp-forms.md` and `docs/reference/boot-camp-messages.md`. This design seeds its forms and emails from them.

**What's in the code today:**
- **Flow `boot-camp`** (`pipeline/migrations/0002_seed_flows.py`; its final step comes from `0004_enrollment_endings.py`). Its phases and steps:
  - *Boot Camp On-boarding:* Send Commitment Form · Send Waitlist 1 Message · Send Waitlist 2 Message · Fill out Commitment Form (Participant) · Send Enrollment Confirmation · Send Calendar Invite · Send pre-course survey · Send Instructor Intro · Active Student
  - *Boot Camp Wait List:* Priority Enrollment - Next Cycle · Never Committed · Make Way for Enlisted
  - *Graduation:* Graduated (`completes_flow`)
- **New enrollments start on Send Commitment Form** (`services.enroll`). Since DES-011, people who tick "Coding boot camp" are enrolled automatically once they're verified. About 3 approved applicants are on prod now, waiting for commitment forms.
- **Sessions:** `userprofile.BootCampSession` has only a `start_date`. A `BootCampSeat` puts an enrollment in at most one session, and an enrollment with no seat is on the waitlist. `userprofile/bootcamp.py` has `assign_session`, which records a `session_change` Activity and moves the enrollment to Send Enrollment Confirmation (Jeff, 2026-10-20). It also has `status_rule`: before the start an enrollment can only be withdrawn, and after it, only dropped or completed.
- **Community partners** are Outreach `hlagents.Lead` rows. Staff import them with the partners CSV at `/agents/leads/import/` (`hlagents.services.import_partners`), which puts each one on the Outreach flow's **Partner** step. Each lead has `contact_email`, `org_name`, `bounces` (from the CSV's Status column) and `opted_out_at`. `hlagents.services.set_opted_out` marks or clears an opt-out. Nothing emails leads yet.
- **Email:** the site only sends signup emails today. They go through allauth's `get_adapter().send_mail` as plain text, using templates that extend `templates/account/email/base_message.txt`. `userprofile.signup.absolute_url` builds links. Prod sends through Google Workspace SMTP as `The HiredLabs Team <info@hiredlabs.org>`.
- **Scheduled work:** `send_signup_reminders` runs daily as the `hl-<env>-signup-reminders` Cloud Run Job. Cloud Scheduler starts it (`infra/terraform/modules/hl-env/main.tf`, the `jobs` map), and deploys update its image (`infra/cloudbuild/deploy.yaml`).
- **Uploads** go to `MEDIA_ROOT` locally and to the GCS bucket in the cloud (`STORAGES` in `cloud.py`).
- **Test data:** `load_dev_data` deletes every user, then builds data with factory-boy. That can't run on stage, and there are no user fixtures.
- **Contact and related plans:** staff record contact by hand as `email` Activity rows. `Profile.dnc` marks do-not-contact. DES-001 (`assignee-notifications.md`) and DES-006 (`nurture-flow.md`) plan emails and scheduled jobs of the same shape.

## 2. Goals
From the start date to the last survey, the site sends every routine email for a cohort, to partners and to applicants, on schedule, and records it. Staff set the date, keep the partner list, decide who gets a seat, and handle exceptions.

1. **Partner outreach.** Staff turn it on for a session and upload the flyer. The site sends the announcement and both reminders to every reachable community partner, with the flyer attached.
2. **Forms in the site.** The commitment form and the pre- and post-course surveys are hosted by the site. Applicants open them from an emailed link without logging in. Answers are saved against the enrollment and session, shown on the person page, and exported as CSV per session.
3. **A soft commitment.** Applicants can answer "No" or "Other" and explain, and the form still submits. Those answers flag the person for staff and never block them.
4. **Applicant emails:** commitment requests and reminders, the enrollment confirmation with a calendar invite, pre-course information, the pre-course survey, the countdown, the instructor intro, the post-course survey, and the waitlist and drop-out messages.
5. **Steps move themselves** when the site does the work: sending the commitment form, receiving it, the commitment deadline, and the start date.
6. **Copy is editable without a deploy.** Staff edit email subjects and bodies, and form questions, in Django admin.
7. **Staff stay in control.** Applicant emails and partner outreach are off for a session until staff turn them on. Staff can also pause emails for one person, see what has been sent and what's next, send a message now, and preview every email.
8. **Safe by construction.** No message is sent twice, and nobody gets a pile of emails at once. DNC people, paused enrollments, opted-out partners and partners with too many bounces get nothing.
9. **Test data.** JSON fixtures load enough test applicants, partners and a session into dev or stage to walk the whole process by hand.

**Not goals:**
- **Self-service for applicants.** Emails have no "can't make it" or "withdraw me" links. Applicants reply to `info@hiredlabs.org`, and staff make the change (Jeff, 2026-12-04). The participant portal (DES-004) may add this later.
- **Seat limits and automatic waitlist offers** (no capacity, Jeff).
- **Emails to staff.** The dashboard is the signal, and DES-001 can add email.
- **Importing past cohorts.** This starts with the upcoming cohort.
- **Intake emails** from the reference messages: Incomplete Application, Rejection, and Waitlist 1 and 2 for officers. They belong to veteran review, not the boot camp flow.
- **Testimonial requests and post-event outreach.** They're also in the reference messages, but aren't part of a cohort's routine.
- **Attendance tracking and deciding who graduates.** Staff still move people to Graduated.
- **Reading replies into the site, and text messages.**
- **Keeping the partner list current.** Staff still do that: they import the CSV, or edit leads in `/agents/`.

## 3. Design

### 3.1 The `bootcamp` app
A new app, **`bootcamp`**, holds sessions and seats, the forms, the email copy, the schedule and the staff session pages.

`BootCampSession` and `BootCampSeat` move in from `userprofile`, and so does `userprofile/bootcamp.py` (Jeff approved the move). The move is state-only: `SeparateDatabaseAndState`, with `db_table` kept as `userprofile_bootcampsession` and `userprofile_bootcampseat`, so no data moves. Imports in `userprofile`, `pipeline` views and `load_dev_data` are updated to match.

`pipeline` still knows nothing about boot camps. The app plugs in through hooks, as `status_rule` already does.

### 3.2 Sessions
New fields on `BootCampSession`. All are optional, so existing rows still save.

| Field | Type | Use |
|---|---|---|
| `end_date` | Date | Post-course survey timing. The form fills in `start_date` + 37 days (the sixth week's Thursday) |
| `class_days` | Char, default `TU,TH` | Calendar recurrence and copy |
| `class_start_time`, `class_end_time` | Time (Pacific), defaults 18:00 and 19:30 | Calendar invite and copy |
| `meeting_url` | URL | The Zoom link in confirmations, the countdown and the intro |
| `location_note` | Text | Optional in-person venue, shown as written |
| `instructor` | FK User, null | The instructor intro's name and signature |
| `flyer` | File (PDF, at most 5 MB) | Attached to every partner email |
| `applicant_emails_enabled` | Bool, default False | Turns on this session's applicant emails (§3.6) |
| `partner_outreach_enabled` | Bool, default False | Turns on this session's partner emails (§3.5) |

- **Applicant emails** can't be turned on until `end_date`, both times and `meeting_url` are set. **Partner outreach** can't be turned on until the session has a `flyer`. The form says what's missing.
- A new `schedule_text` property gives "Tuesdays and Thursdays, 6:00–7:30 pm Pacific".

### 3.3 Email copy, editable in admin
Every email's wording is a row staff can edit. The layout around it stays in code.

- **`EmailTemplate`:** `key` (unique, one per touchpoint in §3.4 and §3.5), `subject`, `body`, `updated_by`, `updated_at`.
  - A data migration seeds one row per key from `boot-camp-messages.md`, or from its inclusive rewrite `docs/reference/boot-camp-messages-inclusive.md` once Jeff approves it. Dates, times, names and links are replaced with placeholders.
  - Touchpoints with no reference text are seeded with short copy written for this design: the countdowns, pre-course information and the waitlist check-in.
  - Staff can't delete rows in admin, so every touchpoint always has copy.
- **Placeholders** are written `{name}`, and `{{` and `}}` give literal braces. Each key has its own allowed list, for example `{first_name}`, `{start_date}`, `{end_date}`, `{schedule}`, `{meeting_url}`, `{form_link}`, `{instructor_name}`, `{next_start_date}` and `{signup_url}`.
  - Saving in admin rejects an unknown placeholder and names it.
  - The change page lists the allowed placeholders and shows a preview with sample values.
- **Format:**
  - The body is plain text with light Markdown: `**bold**`, `[text](url)`, `- ` lists, and blank lines between paragraphs.
  - It's sent as plain text, plus an HTML version rendered with the `markdown` package (new dependency, pinned at BA1). Placeholder values are HTML-escaped before rendering.
  - The reference texts already use this style.
- **The layout stays in files:** `bootcamp/email/base.txt` and `.html`. They hold the greeting fallback, the line "Questions? Reply to this email", and, for partners only, the opt-out line.
- **Changes are logged:** every save is recorded in the admin log (`LogEntry`), with the old subject and body in the change message. Staff can then see who changed the copy and roll it back by hand.

**Form questions** are edited in admin too (§3.7). Question text and form intros take the same placeholders, for example `{start_date}`, `{end_date}` and `{schedule}` in the commitment form's first question.

### 3.4 Applicant touchpoints
Each message is a **touchpoint**, with a key, a trigger and an `EmailTemplate`. The schedule is a list in `bootcamp/schedule.py`, so it's reviewed in code rather than configured in a table.

In the table, *S* is the session start date and *E* the end date. The day offsets for the countdown and the waitlist check-in are as Jeff confirmed. "Confirmed" is the new step in §3.9.

| Key | Who | When | Copy (reference) | Then |
|---|---|---|---|---|
| `waitlist_welcome` | Boot Camp enrollment with no seat | Once, on arrival | Waitlist 3: Late Enrollment (approved; priority for the next cohort) | — |
| `waitlist_checkin` | Still waitlisted, no seat | Every 60 days after the last boot camp email | New: you're still on the list; reply if you're no longer interested | — |
| `commitment_request` | Seat, on Send Commitment Form | On getting the seat | Commitment form, first attempt, plus the form link | Move to Fill out Commitment Form |
| `commitment_reminder` | Commitment not submitted | Request + 3 days, if that's before S − 1 | Commitment form, second attempt | — |
| `commitment_final` | Commitment not submitted | S − 1 | Commitment form, final attempt ("starts tomorrow… last chance") | — |
| *(deadline)* | Commitment not submitted | S, on the first run | No email | Move to Never Committed and remove the seat. Nothing else (Jeff) |
| `confirmation` | Commitment submitted, has a seat | On submit | Enrollment Confirmation, with the `.ics` attached | Move to Confirmed |
| `countdown_4w` | Confirmed | S − 28 | New: four weeks to go | — |
| `pre_course_info` | Confirmed | S − 14 (catch-up) | New, from the instructor intro: what to set up (PythonAnywhere), what to expect | — |
| `pre_course_survey` | Confirmed | S − 10 (catch-up) | Pre-Course Survey ("Coding Boot Camp starts next week"), plus the form link | — |
| `countdown_1w` | Confirmed | S − 7 | New: one week to go, with the join link | — |
| `countdown_3d` | Confirmed | S − 3 | New: a checklist (device, browser, quiet place, join link) | — |
| `instructor_intro` | Confirmed | S − 1 | Instructor Introduction ("see you tomorrow"), signed with `{instructor_name}`, with the join link | — |
| `countdown_day` | Confirmed | S, at 9 am | New: today at 6:00 pm, with the join link | Move to Active Student |
| `post_course_survey` | Confirmed in this session, any status except withdrawn | E + 1 | Post-course survey heading, plus the form link | Reminders at E + 4 and E + 8 |
| `dropout_checkin` | Status set to dropped | The next morning | Drop-out Email (recordings, next session, Discord) | — |
| `session_update` | Confirmed, and staff ticked "email confirmed people" | When the session details are saved | New: what changed, with a new `.ics` | — |

**Conditional lines.** While the pre-course survey isn't submitted, `countdown_3d` and `instructor_intro` add a line with the survey link, as the reference intro does. So the survey gets no reminder emails of its own.

**Rules for every applicant touchpoint:**
- **Sent once.** A `Message` row (§3.6) with a unique key per enrollment, touchpoint and session makes every send idempotent.
  - When someone's session changes, the session-based touchpoints become due again for the new session.
  - The waitlist check-in adds a counter to its key, so it can repeat.
- **Catch-up or skip.** A countdown whose date has already passed when someone is confirmed is skipped, because "four weeks to go" is wrong at two weeks. Touchpoints marked *catch-up* are still sent until *S* if they were missed.
- **One a day.** Each person gets at most one scheduled email a day. Extra due ones roll to the next day, oldest first.
  - Exempt, because they're expected or time-critical: event replies (`confirmation`, `session_update`), `commitment_final`, `instructor_intro` and `countdown_day`.
- **Quiet hours.** Scheduled sends happen only between 8 am and 7 pm Pacific.
- **Who gets nothing:**
  - people with `Profile.dnc` set, and users with no email address
  - enrollments with status paused, rejected or no-show
  - enrollments whose emails are paused (§3.8)
  - sessions with `applicant_emails_enabled` off
  - ended enrollments, except for `post_course_survey` and `dropout_checkin`
- **The waitlist touchpoints** need only the global switch (§3.6), because they have no session.

**Why seats aren't automatic.** There's no capacity limit, but enlisted veterans get priority, and officers wait. The site doesn't decide who is enlisted, so staff still give seats. On the session page that's one action for many people at once (§3.8).

### 3.5 Partner outreach
| Key | When | Copy (reference) |
|---|---|---|
| `partner_announcement` | When staff turn on `partner_outreach_enabled` for the session | Outreach Email #1 |
| `partner_reminder_2w` | S − 14 | Outreach Email #2 |
| `partner_reminder_1w` | S − 7 | Outreach Email #3 |

- **Recipients:** Outreach leads on the Partner step that are approved, have a `contact_email`, aren't opted out, and have fewer than `BOOTCAMP_PARTNER_MAX_BOUNCES` bounces (default 3).
  - Staff keep the list in `/agents/`: they re-import the CSV or edit a lead. Partners added after the announcement get the next reminder, not the announcement.
- **One email per partner**, never a shared To or Bcc line, so addresses aren't exposed. The flyer is attached as `{start date} Hired Labs coding boot camp.pdf`.
- **Opt-out:** each email ends with "Don't want these emails? [Unsubscribe]". The link goes to `/bootcamp/partners/unsubscribe/<token>/`, which shows a confirm button.
  - Confirming calls `hlagents.services.set_opted_out(lead, True, actor=None)`, which also records it on the lead's timeline.
  - Opted-out partners get nothing more from any session.
- **When outreach was turned on** is kept on the session (`partner_outreach_started_at`, set each time the switch goes from off to on). The announcement goes to partners already on the list then.
- **Skips:** a reminder isn't sent if this partner got any boot camp partner email in the last 4 days. So a late announcement isn't followed at once by a reminder. A reminder whose date passed before outreach was turned on is skipped.
- **Recorded:** each send is a `Message` row and an `email` Activity on the lead's Outreach enrollment ("Automatic: {subject}"), so it shows on the lead page.
- **Volume:** partner emails go out in batches of `BOOTCAMP_PARTNER_BATCH` per run (default 50, so up to 600 a day on the hourly schedule). That keeps the job well inside Google Workspace's daily sending limit. They don't count toward an applicant's one-a-day rule.
- **The session page** shows the partner count, and for each touchpoint how many were sent, are still to go, or were skipped and why. It also has a preview with the flyer.

### 3.6 Sending, recording and running
- **`bootcamp/mail.py`:** `send(enrollment, touchpoint, session, context)` works the same for people and for leads:
  1. It checks the rules above.
  2. It claims the `Message` row with `get_or_create` inside a transaction. An existing row means the message was already sent, so it stops.
  3. It renders the `EmailTemplate` into the layout and sends it with `Reply-To: info@hiredlabs.org` (setting `BOOTCAMP_REPLY_TO`), attaching the `.ics` or the flyer.
  4. It records an `email` Activity with `actor=None` (the person's or the lead's).
- **Failures:** a failed send deletes the claimed row, so the next run retries it. The error is logged and counted in the job output.
- **`Message`** fields: `enrollment`, `session` (null for waitlist touchpoints), `touchpoint`, `sent_at`, `subject`, and `sent_by` (null when automatic; the staff member for **Send now**). It's unique on (enrollment, touchpoint, session).
- **Calendar invite:** `bootcamp/calendar.py` builds a `VEVENT` with:
  - `RRULE:FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=<E>` (from `class_days`)
  - `meeting_url` as both location and URL
  - a stable `UID` per session, and a `SEQUENCE` that goes up with each `session_update`
  It's attached to `confirmation` as `boot-camp.ics`, and the email also has an "Add to Google Calendar" link. It's written by hand, with no new dependency.
- **Shared helper:** `pipeline/mail.py` gets `send_to_person(...)`, which checks DNC, sends a templated email and records an Activity. DES-006 can reuse it, and whichever of the two ships first adds it.
- **Runner:** `bootcamp.runner.run(now=None, enrollment=None, session=None)` loads:
  - open Boot Camp enrollments
  - ended ones that may still be due a post-course survey or the drop-out email
  - partners, for each session with outreach on
  It loads their seats, sessions, form requests and messages in a fixed number of queries, then applies §3.4 and §3.5. It's idempotent: two runs in a row send nothing new.
- **Command `send_bootcamp_messages`,** shaped like `send_signup_reminders`:
  - `--dry-run` lists who would get what and which steps would move.
  - `--session <id>` limits it to one session.
  - Failures are collected and raise `CommandError` at the end.
- **Job:** add `bootcamp-messages` to the Terraform `jobs` map, with its own scheduler and a `bootcamp_messages_schedule` variable (null means off). The schedule is `0 8-19 * * *` Pacific, hourly in quiet hours. The image update goes in `deploy.yaml`.
- **Events don't wait for the hour.** These call `run(enrollment=...)` through `transaction.on_commit`:
  - a seat is assigned, or a form is submitted
  - a status is set to dropped
  - staff move a Boot Camp enrollment's step
  For step and status changes, `pipeline.services` gets an `AFTER_CHANGE_HOOKS` list, like `STATUS_RULES`, that `move_to_step`, `enroll`, `set_status` and `reopen` call on commit. `bootcamp` registers its hook in `AppConfig.ready`.
  Turning on partner outreach starts `run(session=...)` the same way. Event sends ignore quiet hours but obey everything else.
- **Kill switch:** the `BOOTCAMP_AUTOMATION_ENABLED` setting stops all sending, to applicants and to partners. It's read from env, with default False in `base.py` and True in `cloud.py`.

### 3.7 Forms
- **`FormTemplate`:** `kind` (`commitment`, `pre_course`, `post_course`), `title`, `intro`, `active`. There's one active template per kind.
- **`Question`** fields:
  - `template`, `order`, `text`, `help_text`, `required`
  - `kind`: short text, paragraph, one choice, several choices, or scale
  - `choices`: one per line, used by the choice kinds
  - `allow_other`: adds "Other: ___" to a choice question
  - `scale_min`, `scale_max`, `scale_min_label`, `scale_max_label`
  - `expected`: optional. Any other answer flags the response.
- **`FormRequest`:** one per enrollment, kind and session. Fields: `enrollment`, `session`, `template`, `sent_at`, `submitted_at`. Unique on (enrollment, template kind, session).
- **`FormResponse`:** `request` (one-to-one), `answers`, `flagged` (bool), `submitted_at`.
  - `answers` is a JSON list of `{question_id, question_text, answer, other_text}`. Each answer keeps the question text as asked, so editing a question later doesn't change old answers.
  - `flagged` is set when any answer isn't its question's `expected` value.
- **A soft commitment** (Jeff's comment on draft 1):
  - Required questions must be answered, but "No" and "Other" are valid answers.
  - Every submitted commitment confirms the person (§3.4).
  - A flagged response shows **Check commitment** on the roster, the person page and the dashboard, with the answers a click away. Staff decide whether to follow up, move them to a later session, or leave them.
- **Seeded templates** come from `boot-camp-forms.md`:
  - **Commitment:** Q1 attend all sessions (Yes/No, with Other; `expected` Yes; its text uses `{start_date}`, `{end_date}` and `{schedule}`), Q2 virtual classes (Yes/No, with Other; `expected` Yes), Q3 in person (Yes/No/Maybe), Q4 why (paragraph). All are required.
  - **Pre-course:** six paragraph questions, all optional.
  - **Post-course:** recommend (scale 1–10, "Not likely" to "Very likely"), then six paragraph questions, all required, and Q8 "anything else", optional. Everyone who was confirmed gets the same survey, including people who dropped or never attended. Its heading already covers that.
- **Links and access:**
  - Each emailed link carries `signing.dumps({"r": request.pk}, salt="bootcamp.form")`, accepted for 60 days, at `/bootcamp/form/<token>/`.
  - No login is needed. The token opens only that form.
  - Because the link identifies the enrollment, the "Email confirmation" and "Name confirmation" follow-ups in the reference messages aren't needed any more.
- **Submitting:**
  - A form can be submitted once. Opening it again shows "Thanks, we have your answers".
  - Staff can **Reopen** a request from the person page, which keeps the old response on the timeline.
  - The pages use `templates/new_home_base.html`, work on a phone, and have no Turnstile.

### 3.8 Staff side
- **Session pages** are at `/staff/bootcamp/sessions/` and `/staff/bootcamp/sessions/<id>/`, under a new `bootcamp.manage_sessions` permission given to staff (a Staff group comes with DES-020). They replace creating sessions in admin.
  - **Details form** (§3.2), with the flyer upload, the two on/off switches, and what's missing for each.
  - **Roster:** a row per seat, showing:
    - step
    - commitment (sent, reminded, submitted, flagged)
    - pre-course survey and post-course survey
    - next scheduled message and its date
  - **Give seats:** tick waitlisted people and seat them in one action. Priority Enrollment - Next Cycle comes first, then the rest by date joined. Their commitment requests follow.
  - **Partners:** the count, and per touchpoint how many were sent, are still to go, or were skipped (§3.5).
  - **Preview:** each touchpoint rendered with this session's details and a sample name, plus links to edit its copy in admin.
  - **Exports:** CSV of each form's responses (one column per question) and of the roster.
  - **Changed details:** if session details change after people are confirmed, saving offers **Email confirmed people about the change** (`session_update`). Nothing is sent unless it's ticked.
- **Person panel and person page** (Boot Camp enrollments only):
  - *Boot camp emails:* what has been sent (date, subject, automatic or by whom), then what's due next.
  - *Forms:* each request and its status, with **View answers**, **Reopen** and **Resend link**.
  - **Pause emails** / **Resume**, with an optional reason. These are stored as `BootCampAutomation` (enrollment one-to-one, `paused`, `reason`, `paused_by`, `paused_at`) and recorded on the timeline.
  - **Send now** for any due or skipped touchpoint. **Send again** adds a counter to the key.
- **Dashboard, Boot Camp tab:**
  - New chips: *Check commitment*, *Survey outstanding* (pre-course, after S − 3) and *Emails paused*.
  - A **Needs attention** filter (`?attention=1`).
  - The chips are computed in one extra query for the page.

### 3.9 Steps
Steps where the site now does the work become pass-through, and steps nobody acts on are removed. A data migration does this in BA1:

| Today | After | How it moves |
|---|---|---|
| Send Commitment Form | same | The site sends the form once there's a seat, then moves the person on. With no seat it's the waitlist welcome, and they stay. |
| Send Waitlist 1 Message, Send Waitlist 2 Message | removed | Those are officer Intake emails (out of scope). People on them move to Priority Enrollment - Next Cycle. |
| Fill out Commitment Form (Participant) | same | Submitting moves them on. The deadline moves them to Never Committed. |
| Send Enrollment Confirmation, Send Calendar Invite, Send pre-course survey, Send Instructor Intro | **Confirmed** (Participant: "waiting for the start date") | These emails are touchpoints on the panel, not steps. |
| Active Student | same | The site moves people here on the start date. |
| Wait List steps, Graduated | same | Staff move people, as today. Never Committed is also set by the deadline. |

- **Assigning a seat** moves someone to Send Commitment Form if they haven't committed to that session, and to Confirmed if they have. Nobody at or after Confirmed is moved. This replaces the 2026-10-20 rule (`CONFIRMATION_STEP`).
- **Existing people:**
  - People on the four removed confirmation steps move to Confirmed, with a `step_change` Activity ("Boot camp automation (DES-012)"), and `step_entered_at` is kept.
  - For each of them, `Message` rows are back-filled for whatever their old step shows was already sent by hand, with `subject` "Sent before automation".
  - The migration stops with an error if any enrollment is still on a removed step.
- **No past cohorts are imported.** The approved applicants already on prod start with the next session. Staff give them seats, and the commitment requests follow.

### 3.10 Test fixtures
Jeff asked for plain JSON fixtures, with no scripts, so dev and stage have enough data to walk through the process by hand without signing up each time.

- **`bootcamp/fixtures/bootcamp_test_data.json`** (`python manage.py loaddata bootcamp_test_data`) contains:
  - **Applicants:** 12 users with verified `EmailAddress` rows and `Profile`s. They cover veteran, formerly incarcerated and both statuses, all verified, all with `wants_boot_camp`, and some also with `wants_resume_job_search`.
  - **Their Boot Camp enrollments,** spread across the steps: waitlisted, seated on Send Commitment Form, Fill out Commitment Form, Confirmed, and one each on Active Student and Never Committed.
  - **One test session** about five weeks out, with the class details filled in and both switches off.
  - **Partners:** 5 Outreach leads on Partner, one opted out and one with 3 bounces, so the recipient rules can be seen working.
- **Portable references:** `Flow` and `Step` get natural keys (flow slug, and flow slug plus step title). The fixture refers to steps by name, not by id, which differs between databases. User and other rows use ids from 900001 up, so they don't collide with stage data.
- **Email addresses** are plus addresses on the shared inbox (`info+bc-test-01@hiredlabs.org`), so stage emails land somewhere staff can read them and nothing bounces. Locally, the console backend prints them.
- **Password:** all test users share the password `bootcamp-test`, stored hashed in the fixture. They're applicants with no staff rights.
- **Never load this in prod.** The doc and the fixture's README line say so. Loading it twice is safe, because the ids are fixed.
- Each stage that adds models extends the fixture (form requests and one submitted response, for example) and checks it still loads on a fresh migrate.

### 3.11 Alternatives considered
| Option | Pros | Cons | Why not |
|---|---|---|---|
| Keep Google Forms; the site emails the links | Least code | Responses stay in Sheets; steps can't move themselves; email mismatches need matching by hand | Doesn't remove the manual work |
| Google Forms plus the Forms API | Familiar editor | Service account, polling, matching respondents; quotas | More moving parts than three in-site forms |
| A marketing tool (Mailchimp) for partners and drips | Rich editor, unsubscribe handled | Paid automations; the partner list and enrollment state synced both ways | The site already has the partners, the state and a mailer |
| Email copy in template files | Simplest | Every wording change needs a deploy | Jeff wants staff to edit copy (§5.1) |
| Seat everyone automatically when a session is created | No staff step | Enlisted priority and the officer waitlist are staff judgments | Kept as a one-action staff step (§3.4) |

## 4. Stages (one branch, `feature/idea-012-bootcamp-automation`)
- **BA1, foundations:**
  - the `bootcamp` app, with the session models moved in (§3.1) and the new session fields and form
  - `EmailTemplate` and its admin, with placeholder checks and preview
  - `Message`, `BootCampAutomation`, `pipeline/mail.py` and `AFTER_CHANGE_HOOKS`
  - natural keys for `Flow` and `Step`, and the step migration and back-fill (§3.9)
  - the new seat target, the first version of the fixture, and tests
- **BA2, forms:** the four form models and their admin, the token pages, Reopen and Resend, the seeded templates, flagged commitments, the person-panel *Forms* section, the fixture extended, and tests.
- **BA3, applicant emails:**
  - `schedule.py`, the runner and its rules
  - the seeded applicant copy and the calendar invite
  - the deadline move, the command and the event hooks
  - tests
- **BA4, partner outreach:** recipients, the flyer attachment, the partner touchpoints and batching, the unsubscribe page, the seeded partner copy, and tests.
- **BA5, staff pages:** session list and page, roster, giving seats, partner status, previews, exports, the session-update email, dashboard chips and filter, the person-panel *Boot camp emails* section and pause, and tests.
  - *As built:* the pages are in `bootcamp/session_views.py` and `bootcamp/sessions.py`; the person-panel section is `bootcamp/panel.py`, and the chips and filter are `bootcamp/attention.py`. "What's next" comes from `schedule.plan`, which runs the schedule forward day by day without sending anything.
  - `bootcamp.manage_sessions` is needed as well as `is_staff`. Migration 0009 gives it to every active staff user. Staff added later get it in admin until DES-020's Staff group holds it.
  - The calendar `SEQUENCE` is the session's `invite_sequence`, which goes up with each session-update email and also numbers that email's `Message` key.
  - **Send now** and the session-update email are staff actions, so the site switch doesn't stop them. Send now also ignores the person's pause and the session's switch. The session-update email obeys both.
  - *Survey outstanding* runs from S − 3 to S, for people on Confirmed or Active Student.
- **BA6, infra and rollout:**
  1. Terraform job and scheduler, `deploy.yaml`, settings.
  2. On stage: load the fixture, turn on one session, and walk every touchpoint by moving dates, including partner emails to the test partners.
  3. In prod: `--dry-run`, then turn on the next session only.
  - *As built:* the job is `bootcamp-messages` in the Terraform `jobs` map. Prod sets `bootcamp_messages_schedule`; stage leaves it null and runs the job by hand, like signup reminders, because its database stops nightly. `cloud.py` reads `BOOTCAMP_AUTOMATION_ENABLED` after loading the secret, default True. The stage and prod steps are in `infra/README.md` under *Boot camp emails*. Apply Terraform before the first deploy, because `deploy.yaml` updates the job's image.

Each stage ends with passing tests. BA2–BA5 depend on BA1, and BA3 depends on BA2. BA4 needs only BA1 and the session fields, so it can be built straight after BA1 if partner outreach is needed first (§7).

## 5. Decisions

### 5.1 Decided by Jeff (2026-12-04)
1. **Copy comes from the reference docs.** Forms and emails are seeded from `docs/reference/boot-camp-forms.md` and `boot-camp-messages.md`.
2. **Offsets:** 28, 14, 10, 7, 3, 1 and 0 days for the countdown, and a check-in every 60 days for the waitlist.
3. **Commitment deadline:** move to Never Committed, then stop. The site doesn't offer the seat to anyone; staff handle the waitlist.
4. **No capacity limit.** Staff start another session if demand jumps.
5. **One post-course survey for everyone,** including people who dropped or didn't attend.
6. **Copy is editable in Django admin,** with no deploy needed.
7. **No emails to staff.** The dashboard is enough, and DES-001 can add email.
8. **Reply-To is `info@hiredlabs.org`.**
9. **Start with the upcoming cohort.** No past responses are imported.
10. **The session models move into `bootcamp`.**
11. **No self-service for applicants** in this iteration. Changes go through staff by email or phone.
12. **Partner outreach is included** (announcement and reminders, with the flyer). Keeping the partner list current stays manual, in the outreach leads.
13. **Test fixtures** are plain JSON, with no helper scripts.
14. **The commitment is soft.** Applicants can answer "No" or "Other" and explain, and the form still submits.

### 5.2 Proposed (need agreement)
1. The forms are hosted in the site, with questions edited in admin, rather than kept in Google Forms (§3.11).
2. Form links work without logging in, through signed tokens accepted for 60 days. Each form is submitted once unless staff reopen it.
3. The commitment form is sent only once someone has a seat, and seats are given by staff in one action (§3.4).
4. Giving a seat moves someone to Send Commitment Form, or to Confirmed if they've already committed. This replaces the 2026-10-20 rule.
5. **Commitment cadence:** the request on getting a seat, the second attempt 3 days later, the final attempt at S − 1, and the deadline at S. This follows the reference's three attempts, where the last says "starts tomorrow".
6. **Every submitted commitment confirms the person.** "No" and "Other" flag the response for staff (§3.7).
7. **The survey and intro come from the reference copy:** the pre-course survey email at S − 10, and the instructor intro at S − 1 ("see you tomorrow"). S − 7 is a one-week countdown. While the survey is outstanding, later emails carry a line with its link instead of separate reminders.
8. **The drop-out email is sent automatically** the morning after someone is dropped. Staff can pause emails first if it shouldn't go.
9. **Partner rules:** one email per partner, no more than 2 bounces, an unsubscribe link that marks the lead opted out, and batches of 50 per run.
10. **The steps in §3.9:** four confirmation steps become Confirmed, the two waitlist message steps go, and the site moves people to Active Student on the start date.
11. **Automatic emails are recorded** as `email` Activities with no actor.
12. **Switches:** applicant emails and partner outreach each have their own switch per session, and a global env switch stops everything.
13. **Schedule:** the job runs hourly from 8 am to 7 pm Pacific, as its own Cloud Run Job. Events send at once.
14. **Fixtures:** plus addresses on `info@`, a shared test password, and ids from 900001 up (§3.10).

## 6. Verification
`python manage.py test bootcamp pipeline userprofile hlagents` passes, with new tests:
- **Schedule:**
  - For sessions starting in 40, 20, 9 and 2 days, someone confirmed today gets exactly the expected touchpoints on each day after (time is frozen through the `now` argument).
  - Skipped countdowns are never sent, and catch-up ones only before *S*.
  - Nobody gets more than one scheduled email a day, apart from the exempt ones.
  - The survey line appears only while the survey is outstanding.
- **Commitment:**
  - The second attempt is sent only if it falls before S − 1. The final attempt is sent at S − 1.
  - At *S*, an unsubmitted commitment moves to Never Committed with the seat removed, and nothing is sent.
  - A response with a "No" or "Other" answer submits, confirms and is flagged.
- **Idempotency:** two runs in a row send nothing new. A failed send leaves no `Message` row and is retried. Two runners racing don't double-send.
- **Exclusions:** each of these sends nothing:
  - DNC, no email address, or paused, rejected or no-show status
  - emails paused for the person
  - the session's switch off, or the global switch off
  Ended enrollments get only the post-course survey and the drop-out email.
- **Partners:**
  - Opted-out leads, leads with 3 or more bounces, leads not on Partner and leads with no email get nothing.
  - The flyer is attached.
  - A reminder within 4 days of the last partner email is skipped.
  - Batches stop at the limit and carry on in the next run.
  - Unsubscribe marks the lead and records it, and a bad token is refused.
- **Copy:**
  - An unknown placeholder is rejected in admin.
  - Placeholder values are escaped in the HTML version.
  - Editing a template changes the next email and leaves a log entry.
- **Forms:**
  - A good token opens the right form, while a bad, expired or other-request token is refused.
  - Required questions are enforced.
  - A second submission is refused, and Reopen allows one more.
  - Answers keep the question text after the question is edited.
- **Calendar:** the `.ics` parses (`icalendar`, used in tests only) and has the right recurrence, times, `UID` and `SEQUENCE`.
- **Migrations:**
  - The model move leaves the tables and data in place.
  - People on removed steps end on Confirmed with `step_entered_at` kept, and the back-filled rows match their old step.
  - An enrollment left on a removed step stops the migration.
- **Fixture:** loads on a fresh migrate, loads twice without error, and gives the step spread in §3.10.
- **Command:** `--dry-run` sends and changes nothing. An SMTP failure for one recipient doesn't stop the others, and the run ends in `CommandError`.

**Checks beyond the tests:**
- **Locally,** with `loaddata bootcamp_test_data` and the console backend: turn on the test session, seat a waitlisted person, open the form link from the console, submit with a "No", and see the flag and the confirmation with its `.ics`. Then run `send_bootcamp_messages --dry-run` with the start date moved closer.
- **On stage (BA6):** the same, plus partner outreach to the test partners. Read the emails in Gmail and on a phone, and check the invite in Google Calendar and Outlook.
- **Before prod:** Jeff reads every email in the session preview and edits the copy in admin. Then a dry run against prod data for the next session is checked.

## 7. Open items
- **Inclusive copy.** Drafted for review on 2026-12-04 in `docs/reference/boot-camp-messages-inclusive.md`, with four questions at its end. Once approved, the seeds use it. It adds three placeholders to §3.3's list, `{start_time}`, `{next_session}` and `{discord_url}`, and the last needs a `BOOTCAMP_DISCORD_URL` setting.
**Answer**  Drafts approved - questions answered in docs/reference/boot-camp-messages-inclusive.md
- **Pre-course survey timing.** The reference note says to send the survey on the Friday before class (S − 4). The offsets Jeff confirmed put it at S − 10. This draft keeps S − 10 (§5.2 item 7). Confirm, or move it to S − 4.
**Answer**  Keep the proposed s - 10
- **The next cohort's start date.** If it comes before BA6 can ship, run that cohort by hand and turn automation on for the one after. Alternatively, build BA4 (partner outreach) right after BA1, so at least the partner emails are automated in time.
**Answer** Start date = Jan 12, 2027, so plenty of time to implement this and fire off the first automated flow with partners.
- **Fixture ids and number formatting** (found in BA1). `loaddata` moves each table's id sequence past the fixture's ids, so after loading it on stage every new row gets an id above 900000. With `USE_THOUSAND_SEPARATOR = True` those ids rendered as "900,013" wherever a template prints a raw pk, which breaks the dashboard's selects and htmx targets (and prod would hit it past id 1000).
**Answer** Turn off the separator (done in BA1).

## 8. Changes from draft 1
- **Added:** partner outreach (§3.5), the session `flyer` and `partner_outreach_enabled`, test fixtures (§3.10), natural keys for `Flow` and `Step`, and staff-editable email copy (§3.3).
- **Removed:**
  - self-service footer links, and the "still interested?" one-click answers with their *Leaving* and *Check-in unanswered* chips
  - `capacity` and its warning
  - the *Commitment overdue* chip, because the deadline now moves people itself
- **Changed:**
  - The commitment is soft and flags rather than blocks.
  - The commitment cadence follows the reference's three attempts.
  - The instructor intro moved from S − 7 to S − 1, to match its copy.
  - Survey reminders became a line in later emails.
  - The deadline moves people to Never Committed.
  - The two waitlist message steps are treated as officer Intake emails.
  - The session models move into `bootcamp` now instead of later.
  - The drop-out email was added.
  - The automation switch was split into applicant and partner switches.

## Changelog

- 2026-12-11 — Jeff agreed the doc (draft 2) in chat; recorded in DES-014 C1.
- 2026-12-15 — Done: Jeff confirmed it's live, released in 4.1.0. Moved to `archive/`.

## Backlog entry

Moved here from `backlog.md` (DES-014), as it was:

- **Status:** Planned · **Area:** bootcamp (new app) · **Source:** Jeff's request (2026-12-03)
- **Plan:** `docs/archive/DES-012-bootcamp-automation.md` (draft 2, 2026-12-04: Jeff's answers folded in, §5.2 proposals and three open items left): stages BA1 (foundations, session models moved, editable copy, steps migration, fixtures), BA2 (forms), BA3 (applicant emails), BA4 (partner outreach), BA5 (staff pages), BA6 (infra and rollout). Current forms and email texts are in `docs/reference/`.
- **What:** replace the manual Google Docs, Sheets, Forms and Gmail steps of a boot camp cohort. The site emails community partners the announcement and two reminders with the flyer. The site hosts the commitment form and the pre- and post-course surveys, and sends enrollment confirmations (with a calendar invite), pre-course information as the start date approaches, form reminders, and countdown emails that keep applicants warm between signup and the course start. Waitlisted people get a welcome and a check-in every 60 days. The commitment is soft ("No" flags for staff, never blocks), email copy is editable in admin, and JSON fixtures load test applicants and partners into dev and stage.
- **Notes:** moves `BootCampSession`/`BootCampSeat` and `userprofile/bootcamp.py` into a new `bootcamp` app, and follows the `send_signup_reminders` Cloud Run Job pattern. Partners are the Outreach leads on the Partner step. Changes the 2026-10-20 rule that assigning a session moves people to Send Enrollment Confirmation. Shares a send-and-record helper with DES-006's check-in emails. No self-service for applicants in this iteration (DES-004).
