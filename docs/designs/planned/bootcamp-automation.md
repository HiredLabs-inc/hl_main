# Boot Camp Confirmation Automation (IDEA-012)

Branch `feature/idea-012-bootcamp-automation` (from `develop`), not started.

> **Status:** drafted 2026-12-03. Proposals in §5 are recommendations and still need Jeff's agreement. Open items in §7.

## 1. Context
IDEA-012: "fully automate the coding boot camp confirmation process." Today staff run most of Boot Camp on-boarding by hand, outside the site. They send the commitment form, the pre- and post-course surveys and every email to applicants from Google Docs, Sheets and Forms. Responses live in Sheets, not on the person's record. Nothing keeps applicants warm between signup and the start date, unless someone remembers to write.

What's there today:
- **Flow `boot-camp`** (`pipeline/migrations/0002_seed_flows.py`, final step from `0004_enrollment_endings.py`). Prod steps (`docs/designs/completed/cold-apply-staff-redesign.md`, 2026-10-19):
  - *Boot Camp On-boarding:* Send Commitment Form · Send Waitlist 1 Message · Send Waitlist 2 Message · Fill out Commitment Form (Participant) · Send Enrollment Confirmation · Send Calendar Invite · Send pre-course survey · Send Instructor Intro · Active Student
  - *Boot Camp Wait List:* Priority Enrollment - Next Cycle · Never Committed · Make Way for Enlisted
  - *Graduation:* Graduated (`completes_flow`)
- **New enrollments start on the flow's first step**, Send Commitment Form (`services.enroll`). With IDEA-011, people who tick "Coding boot camp" are enrolled automatically once verified, so they land there right after signup, often before any session exists.
- **Sessions** (`userprofile.BootCampSession`) have only a `start_date`. `BootCampSeat` puts an enrollment in at most one session, and no seat means waitlist. Sessions are created in Django admin. `bootcamp.assign_session` records a `session_change` Activity and moves the enrollment to Send Enrollment Confirmation unless it's already at or past that step (Jeff, 2026-10-20).
- `bootcamp.status_rule`: once a session has started, the enrollment can be dropped or completed, not withdrawn. Before that it can only be withdrawn.
- **Email:** the only participant emails the site sends are signup ones. They go through allauth's `get_adapter().send_mail` with plain-text templates extending `templates/account/email/base_message.txt`. Links are built with `userprofile.signup.absolute_url`, which falls back to `PUBLIC_BASE_URL`. Prod sends through Google Workspace SMTP as `The HiredLabs Team <info@hiredlabs.org>`.
- **Scheduled work:** `send_signup_reminders` runs daily as the `hl-<env>-signup-reminders` Cloud Run Job, started by Cloud Scheduler (`infra/terraform/modules/hl-env/main.tf`, the `jobs` map). Deploys update the job image (`infra/cloudbuild/deploy.yaml`).
- Staff record contact by hand as `email` Activity rows. `Profile.dnc` marks do-not-contact, and nothing in `pipeline` checks it yet.
- Related plans: IDEA-001 (`assignee-notifications.md`) and IDEA-006 (`nurture-flow.md`) both add emails and scheduled jobs in the same shape. The public pages promise "Attend both weekly classes for six weeks" (`templates/how_it_works.html`).

## 2. Goals
From signup to the last survey, the site sends everything an applicant receives, on schedule, and records it on their timeline. Staff handle exceptions; they don't send routine messages.

1. **Forms in the site.** The commitment form and the pre- and post-course surveys are hosted by the site. Applicants open them from an emailed link without logging in. Answers are saved against the enrollment and session, shown on the person page, and exported as CSV per session. This replaces the Google Forms and Sheets.
2. **Enrollment confirmation.** When an applicant commits to a session, they get a confirmation with the dates, class times, how to join, and a calendar invite (`.ics`).
3. **Pre-course information** goes out as the start date approaches: what to set up, what to expect, the pre-course survey and the instructor intro.
4. **Reminders.** Unanswered forms are chased on a fixed cadence, and each form has a deadline after which staff are told.
5. **Countdown emails** keep committed applicants warm: weeks to go, days to go, tomorrow and today, each with the join details.
6. **Waitlist keep-warm.** People without a session hear that they're on the list and get an occasional "still interested?" check with one-click answers, so the list stays real.
7. **Self-service changes.** Every email has a link for "I can't make this session" (back to the waitlist) or "Withdraw me", so staff don't have to process replies by hand.
8. **Steps move themselves** when the site does the work: sending the commitment form, receiving it, confirming, and the start date arriving.
9. **Staff stay in control.** Automation is off for a session until staff turn it on. Staff can pause it for one person, see what has been sent and what's next, send a message now, and preview every email for a session.
10. **Safe by construction.** No message is sent twice. Nobody gets a pile of emails at once. DNC people, and paused, rejected or no-show enrollments, get nothing.

**Not goals:** a general-purpose email marketing or newsletter tool. Emails editable by staff in the browser (templates are files, as today; see §7). Attendance tracking and deciding who graduates (staff still move people to Graduated). Reading replies into the site. Text messages. Importing past Google Forms responses (see §7). Changes to the Resume & Job Search, Nurture or lead flows.

## 3. Design

### 3.1 Where the code lives
A new app, **`bootcamp`**, holds the forms, the message schedule, the emails and the staff session page. `userprofile/bootcamp.py` has grown past session seating, and this would double it. `BootCampSession` and `BootCampSeat` stay in `userprofile` for now, and the new app imports them, so this design needs no model move. Moving them is a later cleanup (§7). `pipeline` still knows nothing about boot camps: the app plugs in through hooks, as `status_rule` already does.

### 3.2 Sessions get the details emails need
New fields on `BootCampSession`, all optional so existing rows still save:

| Field | Type | Use |
|---|---|---|
| `end_date` | Date | Post-course survey timing. Defaults to `start_date` + 6 weeks − 1 day in the form. |
| `class_days` | Char, e.g. `TU,TH` | Calendar recurrence and email copy |
| `class_start_time`, `class_end_time` | Time (Pacific) | Calendar invite and emails |
| `meeting_url` | URL | Join link in confirmations and countdowns |
| `location_note` | Text | "Online", or a room, shown as written |
| `instructor` | FK User, null | Instructor intro email (name, short bio from `instructor_bio`) |
| `instructor_bio` | Text | Instructor intro email |
| `capacity` | Int, null | Shown on the session page. Not enforced (§7). |
| `automation_enabled` | Bool, default False | Master switch for this session's emails (§3.6) |

- A session can't turn on automation until `end_date`, `class_days`, both times and `meeting_url` are set. The session form says what's missing.
- `label` stays the same. A new `schedule_text` property gives "Tuesdays and Thursdays, 6–8 pm Pacific".

### 3.3 Forms
Staff edit the forms' questions in Django admin, as with sessions today, without a deploy.

- **`FormTemplate`:** `kind` (`commitment`, `pre_course`, `post_course`), `title`, `intro` (text shown above the questions), `active`. One active template per kind.
- **`Question`:** `template`, `order`, `text`, `help_text`, `kind` (short text, long text, one choice, several choices, 1–5 scale, yes/no, agree checkbox), `choices` (one per line), `required`.
- **`FormRequest`:** one per enrollment, kind and session. Fields: `enrollment`, `session` (null for waitlist check-ins), `template`, `sent_at`, `reminder_count`, `last_reminded_at`, `due_at`, `submitted_at`. Unique on (enrollment, template kind, session).
- **`FormResponse`:** `request` (one-to-one), `answers` (JSON list of `{question_id, question_text, answer}`), `submitted_at`. Each answer keeps a copy of the question text as asked, so editing a question later doesn't change old answers.
- **Commitment checks:** the commitment template's required "agree" questions are the commitment itself (attend both weekly classes for six weeks, and so on). If any is unchecked, the form doesn't submit.

**Links and access.**
- Each emailed link carries `django.core.signing.dumps({"r": request.pk}, salt="bootcamp.form")`, checked with a `max_age` of 60 days. The page is `/bootcamp/form/<token>/`.
- No login is needed: applicants rarely remember a password they set weeks ago, and the token only opens that one form. A logged-in applicant opening the link is fine too.
- A form can be submitted once. Opening it again shows "Thanks, we have your answers" and the date. Staff can **Reopen** a request from the person page, which clears `submitted_at` and keeps the old response on the timeline.
- Pages use the public site's layout (`templates/new_home_base.html`), work on a phone, and have no Turnstile: the token already proves who it is.

**Seeding.** A data migration creates the three templates with the questions from the current Google Forms, once Jeff shares them (§7).

### 3.4 What gets sent, and when
Each message is a **touchpoint** with a key, a trigger and a template. The schedule is a list in `bootcamp/schedule.py`, so it's reviewed in code, not configured in a table. Times are relative to the session start date *S* and end date *E*. The waitlist touchpoints don't need a session.

| Key | Who | Trigger | Content | Then |
|---|---|---|---|---|
| `waitlist_welcome` | On Send Commitment Form or a Wait List step, no seat | Once, on arrival | You're on the list; we'll email when dates are set; links to withdraw | — |
| `waitlist_checkin` | Waitlisted, no seat | Every 60 days after the last boot camp email | "Still interested?" with **Yes, keep me on the list** / **No, take me off** links | No → withdrawn, reason "Left waitlist by email link". No answer to two in a row → staff see *Waitlist check-in unanswered* (§3.7) |
| `commitment_request` | Has a seat, on Send Commitment Form | On arrival | Session dates and times, what commitment means, form link, deadline | Move to Fill out Commitment Form |
| `commitment_reminder` | Commitment not submitted | 3 and 7 days after the request | Short nudge, form link, deadline | — |
| *(deadline)* | Commitment not submitted | `due_at` = the later of request + 10 days and S − 10 days, capped at S − 3 days | No email | Staff see *Commitment overdue* |
| `confirmation` | Commitment submitted, has a seat | On submit | You're in: dates, schedule, join link, what's next. `.ics` attached | Move to Confirmed |
| `waitlist_committed` | Commitment submitted, no seat (seat removed meanwhile) | On submit | Thanks; you'll have priority for the next session | Move to Priority Enrollment - Next Cycle |
| `countdown_4w` | Confirmed | S − 28 | Four weeks to go; what the course covers | — |
| `pre_course_info` | Confirmed | S − 14 (catch-up) | What to set up (free browser tools, accounts), what to expect | — |
| `pre_course_survey` | Confirmed | S − 10 (catch-up) | Survey link | Reminders at S − 6 and S − 3 if not submitted |
| `instructor_intro` | Confirmed | S − 7 (catch-up) | Meet your instructor (name, bio, from the session) | — |
| `countdown_3d` | Confirmed | S − 3 | Checklist: device, browser, join link, calendar | — |
| `countdown_1d` | Confirmed | S − 1 | Tomorrow at {time}: join link | — |
| `countdown_day` | Confirmed | S, at 9 am | Today at {time}: join link | Move to Active Student |
| `post_course_survey` | Reached Active Student in this session; active, completed or dropped | E + 1 | Survey link, thanks | Reminders at E + 4 and E + 8 |

**Rules that apply to every touchpoint:**
- **Sent once.** A `Message` row (§3.5) with a unique key per (enrollment, touchpoint, session) makes every send idempotent. Changing someone's session makes the session-based touchpoints due again for the new session. A person moved from the March session to May gets a new commitment request and confirmation for May.
- **Catch-up vs. skip.** A countdown whose date has passed by the time someone is confirmed is skipped: a "four weeks to go" email is wrong at two weeks. Touchpoints marked *catch-up* (pre-course info, survey, instructor intro) are still sent if missed, until *S*.
- **One a day.** At most one scheduled email per person per day. Extra due ones roll to the next run, oldest first. Event replies (`confirmation`, `waitlist_committed`) and `countdown_1d` and `countdown_day` are exempt, because they're expected or time-critical. So someone confirmed five days before *S* gets the confirmation today, pre-course info tomorrow, then the survey and the intro on later days, before the countdowns.
- **Quiet hours.** Scheduled sends happen between 8 am and 7 pm Pacific (§3.6).
- **Who never gets email:** `Profile.dnc`; users without an email; enrollment status paused, rejected or no-show; enrollments with automation paused (§3.7); sessions with `automation_enabled` off. Ended enrollments get nothing except the post-course survey (completed or dropped).
- **Footer links.** Every boot camp email ends with "Can't make it?" → `/bootcamp/change/<token>/`. That page offers **Move me to a later session**: removes the seat with `assign_session(..., None)` and moves the enrollment to Priority Enrollment - Next Cycle. It also offers **Withdraw me**: before the session starts, sets status withdrawn with reason "Withdrew by email link". After the start, it's "Tell us you're leaving", which records a note and alerts staff (§3.7), because dropping a student is a staff decision under `status_rule`. Each action writes the usual Activity with `actor=None`.

### 3.5 Sending and recording
- **`bootcamp/mail.py`:** `send(enrollment, touchpoint, session, context)`. It:
  1. checks the rules above;
  2. claims the `Message` row (`get_or_create` inside a transaction; an existing row means it was already sent, so stop);
  3. renders `bootcamp/email/<key>_subject.txt` and `_message.txt` (extending `account/email/base_message.txt`) and sends with `Reply-To: settings.BOOTCAMP_REPLY_TO` (default `info@hiredlabs.org`);
  4. records an `email` Activity on the enrollment: `text` is "Automatic: {subject}", `actor=None`.
- A send failure deletes the claimed row, so the next run retries. The error is logged, and the failure count shows in the job's output.
- **`Message`:** `enrollment`, `session` (null for waitlist), `touchpoint`, `sent_at`, `subject`, `sent_by` (null for automatic; the staff member for **Send now**). Unique on (enrollment, touchpoint, session). The waitlist check-in adds a counter to its key (`waitlist_checkin:3`), so it can repeat.
- **Calendar invite:** `bootcamp/calendar.py` builds a `VEVENT` with `RRULE:FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=<E>`, the `meeting_url` as location and URL, and a stable `UID` per session. It's attached to `confirmation` as `boot-camp.ics`, and the email also has an "Add to Google Calendar" link. Small enough to write by hand; no new dependency.
- **Shared helper.** The "check DNC, send a templated email, record an Activity" part is the same as IDEA-006's check-in email (§3.5 there). Put it in `pipeline/mail.py` as `send_to_person(person, enrollment, template_prefix, context, actor, reply_to)`, so whichever ships first adds it and the other reuses it. Boot-camp rules and `Message` stay in `bootcamp`.

### 3.6 Running the schedule
- **`bootcamp.runner.run(now=None, enrollment=None)`** loads open Boot Camp enrollments, plus ended ones that may be due a post-course survey. It loads their seats, sessions, requests and messages in a fixed number of queries, works out the due touchpoints for each, and applies the rules in §3.4. It is idempotent: running it twice in a row sends nothing new.
- **Command `send_bootcamp_messages`**, shaped like `send_signup_reminders`: `--dry-run` lists who would get what and which steps would move; `--session <id>` limits it. Failures are collected and raise `CommandError` at the end, so the Cloud Run execution shows as failed.
- **Job:** add `bootcamp-messages = ["python", "manage.py", "send_bootcamp_messages"]` to the Terraform `jobs` map, with its own scheduler and a `bootcamp_messages_schedule` variable (null = off). Proposed `0 8-19 * * *` Pacific, hourly in quiet hours. Add the image update to `deploy.yaml` beside `signup-reminders`. Stage's database is stopped at night, so stage runs are fine.
- **Events don't wait for the hour.** After a session is assigned, a form is submitted, a footer link is used, or staff move a Boot Camp enrollment's step, `run(enrollment=...)` is called through `transaction.on_commit`. Applicants get the confirmation within seconds of committing.
  - For step moves, `pipeline.services` gets a small `AFTER_CHANGE_HOOKS` list, like `STATUS_RULES`, that `move_to_step`, `enroll`, `set_status` and `reopen` call on commit. `bootcamp` registers its hook in `AppConfig.ready`, so `pipeline` still doesn't import it.
  - Event-time sends still obey DNC, pause and `automation_enabled`, but not quiet hours.
- **Kill switch:** setting `BOOTCAMP_AUTOMATION_ENABLED` (default False in `base.py`, True in `cloud.py`; read from env so it can be turned off without a deploy) stops all sending, both scheduled and event.

### 3.7 Staff side
- **Session page** (`/staff/bootcamp/sessions/`, `/staff/bootcamp/sessions/<id>/`, needs a new `bootcamp.manage_sessions` permission given to staff). It replaces creating sessions in admin.
  - Session details form (§3.2), with **Automation on/off** and the list of missing fields.
  - **Roster:** one row per seat, with the step, commitment (sent, reminded, submitted, overdue), pre-course survey, post-course survey, and the next scheduled message and its date.
  - **Invite from the waitlist:** tick waitlisted people (ordered by step: Priority Enrollment - Next Cycle first, then date joined) and give them seats in one action. That sends commitment requests (§3.4). A capacity warning shows if seats would exceed `capacity`.
  - **Preview emails:** each touchpoint rendered with this session's details and a sample name, so copy and links can be checked before turning automation on.
  - **Exports:** CSV of each form's responses for this session (one column per question), and of the roster.
  - **If session details change** after people are confirmed (times, link, dates), saving offers **Email confirmed people about the change**. That sends `session_update` with a new `.ics` (same `UID`, higher `SEQUENCE`, so calendars update the existing event). It doesn't happen unless ticked.
- **Person panel and person page,** Boot Camp enrollments only:
  - *Boot camp emails*: sent messages (date, subject, automatic or by whom), then the next due ones and their dates.
  - *Forms*: each request and its status. **View answers** opens the response. **Reopen** and **Resend link** are available.
  - **Pause automatic emails** / **Resume**, with an optional reason. Stored as `BootCampAutomation(enrollment one-to-one, paused, reason, paused_by, paused_at)`, and both actions are recorded on the timeline.
  - **Send now** for any due or skipped touchpoint, through the same `send`, so it's still only sent once (unless staff choose **Send again**, which adds a counter to the key).
- **Dashboard,** Boot Camp tab:
  - New chips: *Commitment overdue*, *Survey outstanding* (pre-course, after S − 3), *Leaving* (used the footer link after the start), *Waitlist check-in unanswered* and *Automation paused*.
  - A **Needs attention** filter (`?attention=1`) shows rows with any of them.
  - The chips are computed from `FormRequest`, `Message` and `BootCampAutomation` in one extra query for the page, like the session column.
- **Emails to staff:** none in this design. If IDEA-001 ships, a *Commitment overdue* chip could feed the assignee's stuck digest; until then the dashboard is the signal (§7).

### 3.8 Steps
Steps where the site now does the work become pass-through, and the ones nobody acts on go. Data migration (stage BA1):

| Today | After | How it moves |
|---|---|---|
| Send Commitment Form | Send Commitment Form | Site sends the form once there's a seat, then moves on. Without a seat it's the waitlist welcome, and they stay. |
| Send Waitlist 1 Message, Send Waitlist 2 Message | removed | Replaced by `waitlist_welcome` and `waitlist_checkin`. People on them move to Priority Enrollment - Next Cycle. |
| Fill out Commitment Form (Participant) | same | Submitting moves them on |
| Send Enrollment Confirmation, Send Calendar Invite, Send pre-course survey, Send Instructor Intro | **Confirmed** (Participant: "waiting for the start date") | Confirmation, invite, survey and intro are touchpoints shown on the panel, not steps |
| Active Student | same | Site moves them on the start date |
| Wait List steps, Graduated | same | Staff, as today |

- **Assigning a session changes target.** It moves someone to **Send Commitment Form** if they have no submitted commitment for that session, and to **Confirmed** if they do. It doesn't move anyone at or after Confirmed. This replaces the 2026-10-20 rule (*Send Enrollment Confirmation*), which skipped the commitment entirely. `CONFIRMATION_STEP` in `userprofile/bootcamp.py` changes to match.
- **Migration and existing people:**
  - People on the four removed confirmation steps move to Confirmed, with a `step_change` Activity ("Boot camp automation (IDEA-012)") and `step_entered_at` kept.
  - For each of them, `Message` rows are back-filled for the touchpoints that their old step shows were already done by hand: someone on Send Instructor Intro had the confirmation, invite and survey. Each back-filled row has `subject` "Sent before automation", so the runner doesn't send them again.
  - The migration stops with an error if any enrollment is still on a removed step.
- Nothing is sent until staff turn on `automation_enabled` for a session (waitlist touchpoints need the global switch only; see §5 item 9).

### 3.9 Alternatives considered
| Option | Pros | Cons | Why not |
|---|---|---|---|
| Keep Google Forms; the site emails the links and staff paste results | Least code; forms stay familiar | Responses stay in Sheets; no automatic step moves; can't tell who submitted without matching emails by hand | Doesn't remove the manual work this is for |
| Google Forms + Forms API to pull responses | Familiar editor; data reaches the site | Needs a service account with Drive access, polling, and matching respondents to enrollments (prefilled hidden fields are fragile); Forms API quotas | More moving parts than a few in-site forms |
| Apps Script automation on the existing Sheets | No site changes | Logic lives outside the repo, untested, tied to one person's Google account; still doesn't reach the pipeline | Splits the source of truth |
| A marketing tool (Mailchimp, Customer.io) for drips | Rich editor, analytics | Paid tier for automations; enrollment state must be synced both ways; another place for applicant data | The site already has the state and a mailer |
| Hard-coded Django forms per form | Simplest code | Every wording change needs a deploy | Staff change survey questions between cohorts |

## 4. Stages (one branch, `feature/idea-012-bootcamp-automation`)
- **BA1: Foundations.** The `bootcamp` app, session fields and form, `Message`, `BootCampAutomation`, `pipeline/mail.py` (unless IDEA-006 added it), `AFTER_CHANGE_HOOKS`, the step migration and back-fill (§3.8), the new session-assignment target, tests.
- **BA2: Forms.** `FormTemplate`, `Question`, `FormRequest`, `FormResponse`, admin, token pages, Reopen and Resend, seeded templates (needs §7 forms), person-panel *Forms* section, tests.
- **BA3: Schedule and emails.** `schedule.py`, the runner and its rules, the email templates, the calendar invite, footer links and `/bootcamp/change/`, the command, event hooks, tests.
- **BA4: Staff pages.** Session list and page, roster, invite from waitlist, previews, exports, session-update email, dashboard chips and filter, person-panel *Boot camp emails* and pause, tests.
- **BA5: Infra and rollout.** Terraform job and scheduler, `deploy.yaml`, settings. Then on stage: one session with automation on, staff as test applicants, and every touchpoint walked through by moving dates. In prod: `--dry-run`, then turn on for the next session only.

## 5. Proposed decisions (need agreement)
1. The forms move into the site with questions edited in admin (§3.3), rather than keeping Google Forms (§3.9).
2. Form links work without logging in, via signed per-request tokens (60 days), and each form is submitted once unless staff reopen it.
3. The commitment form is sent only once someone has a seat in a session, because it's a commitment to specific dates. Waitlisted people get the waitlist welcome instead.
4. Assigning a session moves people to Send Commitment Form (or to Confirmed if they've already committed to that session), replacing the 2026-10-20 rule.
5. The touchpoint schedule and offsets in §3.4, with the catch-up/skip rule and at most one scheduled email per person per day.
6. The steps in §3.8: four confirmation steps collapse into Confirmed, the two waitlist message steps go, and the site moves people to Active Student on the start date.
7. Automatic emails are recorded as `email` Activities with no actor, because they're contact with the person, unlike IDEA-001's staff nudges.
8. The footer link lets applicants move themselves to the waitlist or withdraw before the start. After the start it only alerts staff.
9. Automation is off per session until staff turn it on, and a global env switch can stop everything.
10. The schedule runs hourly from 8 am to 7 pm Pacific as its own Cloud Run Job, and events send immediately.
11. A new `bootcamp` app holds this. Sessions stay in `userprofile` for now.

## 6. Verification
- `python manage.py test bootcamp pipeline userprofile` passes, with new tests:
  - **Schedule:** for a session starting in 40, 20, 9 and 2 days, someone confirmed today gets exactly the expected touchpoints on each following day (freeze time with a `now` argument). Skipped countdowns are never sent. Catch-up ones are sent before *S* and not after. No more than one scheduled email a day except the exempt ones.
  - **Idempotency:** two runs in a row send nothing new. A failed send leaves no `Message` row and is retried. Concurrent runs don't double-send (two runners racing on the unique constraint).
  - **Exclusions:** DNC, no email, paused, rejected, no-show, automation paused, session automation off and global switch off each send nothing. Ended enrollments get only the post-course survey.
  - **Session change:** moving from session A to B makes B's commitment request due and sends nothing more for A. Moving to the waitlist stops the countdown.
  - **Forms:** a valid token opens the right form, while a bad, expired or other-request token is refused. Required and agree questions are enforced. A second submission is refused. Reopen allows one more. Answers keep the question text after the question is edited. Submitting moves the step and sends the confirmation on commit.
  - **Footer links:** "later session" removes the seat and moves to Priority Enrollment - Next Cycle. "Withdraw" before *S* withdraws. After *S* it only records a note and shows *Leaving*.
  - **Calendar:** the `.ics` parses (`icalendar` in tests only), has the right recurrence, times, `UID` and `SEQUENCE`.
  - **Migration:** people on removed steps end on Confirmed with `step_entered_at` kept, back-filled `Message` rows match their old step, and a leftover enrollment stops it (`pipeline/tests/test_seed_flows.py` style).
  - **Command:** `--dry-run` sends and changes nothing. An SMTP failure for one person doesn't stop others and ends in `CommandError`.
- **Locally** with `load_dev_data` and the console backend: create a session, invite a waitlisted person, open the form link from the console output, submit, see the confirmation and `.ics`, then run `send_bootcamp_messages --dry-run` with the session's start date moved closer.
- **Stage (BA5):** staff as test applicants on a test session, walking every touchpoint by editing dates. Check the emails in Gmail and on a phone, and the calendar invite in Google Calendar and Outlook.
- **Before prod:** Jeff reads every email in the session preview, and a dry run against prod data for the next session is checked.

## 7. Open items
- **The current forms and emails.** Jeff to share the current commitment form, pre- and post-course surveys and the email texts staff send, so BA2 seeds the same questions and BA3's templates start from what works. (Claude can read them from Google Drive if given the links.)
**Answer** Refer to /docs/designs/reference/boot-camp-forms.md  and /docs/designs/referenc/boot-camp-messages.md
- **Offsets.** Are 28, 14, 10, 7, 3, 1 and 0 days right for six-week cohorts that may be announced only a few weeks ahead? Is a 60-day waitlist check-in too often, or not often enough?
**Answer** Those timeframes are correct for both the countdown and the waitlist check-in.
- **Commitment deadline.** When it passes, should the site release the seat automatically (move to Never Committed and offer the seat to the next waitlisted person), or only flag it, as proposed?
**Answer** Move to never committed then stop - do not interact with waitlisted people. That will be done manually by staff.
- **Capacity.** Should seats be capped, with the waitlist invite refusing past `capacity` and released seats offered to the next person automatically? This design only warns.
**Answer** No capacity. New sessions can be started if enrolment is suddenly much more than it has been historically.
- **Dropped students and the post-course survey.** Same survey, a shorter exit survey, or none?
**Answer** Same survey - the existing post-course survey covers that scenario in the heading, and everyone gets one form.
- **Editing email copy without a deploy.** Templates are files, as all site emails are today. If staff want to change wording between cohorts, a DB-stored subject and body per touchpoint, edited in admin and falling back to the file, is a contained add-on.
**Answer** Yes, the content that may change in the templates should be available for edit by staff in the django admin panel without needing any development cycle.
- **Staff alerts.** Should *Commitment overdue* and *Leaving* also email the assignee (fits IDEA-001's digest), or is the dashboard enough?
**Answer** Dashboard is enough - leave this for IDEA-001's implementation.
- **Reply-To.** One shared inbox (`info@hiredlabs.org`) or a boot camp-specific address?
**Answer** `info@hiredlabs.org`
- **Past cohorts.** Import existing Google Sheets responses for the record, or start fresh with the next cohort?
**Answer** Start with the upcoming cohort. There are ~3 approved applicants in the pipeline on prod now that will need commitment forms soon, but they were referrals or random organic site traffic. The full cycle (see Additions below) is about to kick off, since we just set a date.
- **Moving the session models** from `userprofile` into `bootcamp` once this lands, so all boot camp code is in one app.
**Answer** Approved.
- **Participant portal (IDEA-004).** When it exists, logged-in applicants should see their session, forms and the "can't make it" options there too; the token pages stay for email.
**Answer** Out of scope - can be handled in IDEA-004. this iteration has no self-service for participants. Participants/applicants can interact with staff via email/phone for any form corrections or changes.

**Additions** 
A. INCLUDE PARTNER OUTREACH
The outreach section of hl_main should also be included as a step in the boot camp automated message process. Here's the full boot camp cohort iteration:
1. staff sets start date (manual - django admin, doesn't need automation, but can be moved out of django admin according to the proposal in the draft §3.7)
2. staff compiles list of community partners and enures it's up to date (manual - keeping list up-to-date will remain manual, but the list can be kept in the outreach partners db instead of spreadsheets)
3. staff sends email blast with standard message to all listed community partners announcing the start date. There is always a flyer with .pdf attachment - partners expect this. (manual - needs automation).
4. Staff sends reminders to community partners (manual - needs automation)
5. Applicants start signing up through the website, and the flow drafted above begins.

B. SEED_DATA

Add fixtures that can be loaded in dev and staging with test users, so that we have enough users to test these things manually in those environments without having to step through the full login flow each time. No need for helper scripts or anything fancy, just the .json fixtures to load.

**Comments on Draft**

3.3 Forms says, "Commitment checks: the commitment template's required "agree" questions are the commitment itself (attend both weekly classes for six weeks, and so on). If any is unchecked, the form doesn't submit." This is far too strict. People should be able to partially commit, or flat out say they can't commit to it. The "required" language on our website is just for motivation - we aren't really hardasses aobut it. Some participants have done entire courses, but had a conflict on one of the days, so only attended half of the live sessions. They let us know through the commitment form by marking "no" and leaving a comment to explain. The course is very flexible, and the commitment form is a very soft filter attempting to gain a minimum buy-in to help gauge who will actually show up on day one. So far, most people who fill out the form show up.