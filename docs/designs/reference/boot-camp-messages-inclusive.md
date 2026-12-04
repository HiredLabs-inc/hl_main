# Boot camp messages: inclusive draft (for review)

These are draft rewrites of the messages in `boot-camp-messages.md` that seed IDEA-012's emails (`docs/designs/planned/bootcamp-automation.md` §3.3–§3.5). Since 4.0.0 the boot camp has been open to U.S. military veterans and to people who have been incarcerated, but several of these messages speak only to veterans.

Once Jeff approves, BA3 and BA4 seed `EmailTemplate` from this file instead of the originals. After that, staff can keep editing the copy in Django admin.

**How to read it**
- Each message names its touchpoint key and lists its changes:
  - **Inclusive:** wording that only included veterans.
  - **Accuracy:** wording that's out of date now that the site sends the email: Google Forms links, calendar invites sent by hand, and how people opt in to services since IDEA-011.
- Messages with neither kind of change are listed at the end, unchanged apart from placeholders.
- `{placeholders}` are filled in when the email is sent (design §3.3):
  - Dates read like "Tuesday, August 18, 2026", and times like "6:00 pm Pacific".
  - `{schedule}` reads "Tuesdays and Thursdays, 6:00–7:30 pm Pacific".
- The greeting fallback, "Questions? Reply to this email" and the partner unsubscribe line come from the email layout, so they aren't repeated here.

**Wording used throughout** (it matches the Services page, `templates/new_services.html`)
- "veterans and people who have been incarcerated" in prose. "Formerly incarcerated" is used only as the status label.
- Lowercase "veterans", as the site writes it. The originals capitalize "Veteran".
- Enlisted veterans (E-1 to E-9) keep priority, and commissioned and warrant officers stay on the waitlist, as the Services page says. Nothing new is said about priority for people who have been incarcerated, because their criteria aren't set yet (see the questions at the end).
- The mission line becomes "we help veterans and people who have been incarcerated find meaningful work", from the About page and the site description.

---

## Partner emails

### `partner_announcement` (was Outreach Email #1)
**Inclusive:**
- The subject no longer says "for Veterans".
- "US Military Veterans only" becomes both groups.
- The enlisted priority and officer waitlist are kept, as one sentence about veterans.

**Accuracy:** none.

**Subject:** Free online coding boot camp starting {start_date}

Hello, valued community partners,

We're thrilled to announce our next free coding boot camp, starting **{start_date}**, and we hope you'll help us spread the word to the people you serve!

The boot camp is completely free, fully online, and open to **U.S. military veterans and people who have been incarcerated**. Classes meet {schedule} for six weeks, and no coding experience is needed. Veterans who served as enlisted (E-1 to E-9) get priority enrollment. Commissioned and warrant officers are welcome to apply and are enrolled as space becomes available.

More details and the sign-up form are on our website, [hiredlabs.org]({signup_url}), and in the attached flyer. If you qualify yourself, we encourage you to sign up, too!

We're happy to answer any questions you have.

Thank you!

### `partner_reminder_2w` (was Outreach Email #2)
**Inclusive:**
- The subject changed.
- "accepting applications from US Military Veterans" becomes both groups.
- "support Veterans' transitions into tech careers" becomes "help people start careers in tech".

**Accuracy:** none.

**Subject:** Two weeks to go: free coding boot camp starts {start_date}

Hello again, valued community partners,

We're just two weeks away from the start of our next coding boot camp, and we're excited to see the interest growing! The session begins on **{start_date}**, and we're still accepting applications from U.S. military veterans and people who have been incarcerated.

If you know someone who wants to build skills in coding and technology, please share this opportunity with them. The boot camp is fully online, free, and designed to help people start careers in tech. Enlisted veterans (E-1 to E-9) still get priority enrollment, and commissioned and warrant officers are welcome to apply for the waitlist.

Details and the sign-up form are at [hiredlabs.org]({signup_url}), along with the attached flyer.

Thanks again for your support!

### `partner_reminder_1w` (was Outreach Email #3)
**Inclusive:**
- The subject changed.
- "Veterans coding boot camp" becomes "coding boot camp".
- "US Military Veterans looking to jumpstart a career in tech" becomes both groups.
- "any Veterans in your network" becomes "anyone in your network who qualifies".

**Accuracy:** "less than a week" becomes "one week", because the email is sent at S − 7.

**Subject:** One week to go: free coding boot camp starts {start_date}

Dear valued community partners,

With one week until our coding boot camp starts on {start_date}, we wanted to send a final reminder! We're still accepting applications from U.S. military veterans and people who have been incarcerated who are looking to jump-start a career in tech.

Please share this free, online boot camp with anyone in your network who qualifies. Enlisted veterans (E-1 to E-9) get priority enrollment, and commissioned and warrant officers can apply for the waitlist.

All the program information and the sign-up form are at [hiredlabs.org]({signup_url}). Don't hesitate to reach out if you have any questions. We appreciate your help spreading the word!

Best regards,

---

## Applicant emails

### `waitlist_welcome` (was Waitlist 3: Late Enrollment)
**Inclusive:** the mission line about "Veteran underemployment, particularly among enlisted Veterans" becomes the both-groups mission line.

**Accuracy:**
- Covers both cases where someone has no seat: a cohort is already running, or no date is set yet.
- "We'll be in touch with details on how to confirm" now refers to the commitment form the site will send.

**Subject:** Your coding boot camp application

Thank you for your interest in Hired Labs' coding boot camp! At Hired Labs, we help veterans and people who have been incarcerated find meaningful work.

We've received your application, and you're approved to take part at no cost. There isn't a cohort open for registration right now, so you're on our priority list for the next one.

When the next start date is set, we'll email you a short commitment form to confirm your seat.

### `waitlist_checkin` (new; no original)
**Inclusive:** written for both groups. **Accuracy:** no self-service links (design §5.1 item 11), so it asks for a reply instead.

**Subject:** You're still on our coding boot camp list

Hello {first_name},

Just checking in: you're still on our list for Hired Labs' free coding boot camp. We'll email you a commitment form as soon as the next start date is set.

If you're no longer interested, or anything has changed, just reply to this email and let us know.

### `confirmation` (was Enrollment Confirmation: Coding Boot Camp)
**Inclusive:**
- "intended for Veterans who have little or no coding experience" becomes "for people with little or no coding experience".
- "You are still welcome to join because you are a Veteran" becomes "You're still welcome to join".

**Accuracy:**
- Adds the schedule and the Zoom link. The calendar invite is now attached to this email, rather than sent later by the instructor.
- "Unless you explicitly opted out, you may receive an email about resume rewrites" becomes the IDEA-011 rule: people choose that service at signup, and can add it later from their profile.

**Subject:** You're enrolled: coding boot camp starts {start_date}

Thank you for signing up for Hired Labs' coding boot camp, starting **{start_date}**!

**When:** {schedule}, through {end_date}
**Where:** online, on Zoom: {meeting_url}

A calendar invite for every class is attached. Your instructor will follow up with more details as the start date gets closer. In the meantime, reach out if you have any questions.

We're looking forward to seeing you on {start_date}!

---

**Who this course is for**

This course is for people who have **little or no coding experience**, and who may not have a device of their own. All our work is done in free, browser-based tools, so you can use any computer with internet access.

Because the course is aimed at people at the very beginning of their coding journey, **if you already know how to write code, this course may not be for you.** You're still welcome to join, but if you already know the basics of programming and have some experience with Python, the course may not challenge you. **We'll be teaching the absolute basics of computer programming.**

**Devices and systems**

You don't need any particular system. We use only browser-based tools, so you'll need internet access, but it doesn't matter what kind of computer you use.

This is a hands-on course, so phones and tablets aren't recommended. We'll build a simple web application from scratch, and that's hard on a small screen.

Classes are held on Zoom, and a quiet place to focus is essential. We ask everyone to turn on their camera and take part fully with their classmates. This isn't a course you can listen to in the background while doing other things.

Some tools ask you to create an account, and many have paid options. **You won't pay for anything in this course.**

*All we ask is your participation and your feedback!*

**Other Hired Labs services**

If you also asked for help with your resume and job search when you signed up, we'll be in touch about meeting one-on-one. It's free too, but separate from the boot camp, and it doesn't affect your place in it. If you didn't, you can add it any time from your profile.

**Course conduct**

We're all adult professionals, meeting to learn **computer programming only**. We're not meeting to discuss political beliefs, current events, or anything other than programming.

We're not robots, so we can talk to each other like humans, but all conduct must stay professional.

We all bring different knowledge and experiences. We won't tolerate condescending or demeaning conduct toward instructors or other students. We help each other learn through patience and kindness.

Any unprofessional behavior will result in removal from the course.

### `dropout_checkin` (was Drop-out Email)
**Inclusive:** "stay in touch with us and other Vets learning to code" becomes "others learning to code".

**Accuracy:**
- The Google Forms registration link is gone. With no self-service (design §5.1 item 11), people reply to save a seat.
- The next session's date comes from `{next_session}`. It reads "starts Thursday, September 3, 2026", or "will be announced soon" when no date is set. This placeholder is new.
- The Discord link becomes `{discord_url}`. It's a new setting (see the questions at the end).

**Subject:** Checking in about coding boot camp

Hello {first_name},

How are you? I wanted to check in, and to remind you that you can watch the class recordings for as long as we keep them. You're always welcome to join us for a future class.

The next coding boot camp session {next_session}. If you'd like a seat, just reply to this email and we'll save you a spot.

If attending classes isn't for you right now, or there's just too much going on, we completely understand. Use the videos at your own pace, and stay in touch with us and others learning to code on [Discord]({discord_url}).

Learning takes more than six weeks, and we're here to support your journey!

Hope you're doing well!

---

## No inclusive changes needed
These messages don't mention veterans. They're seeded as written, with placeholders, plus the small accuracy edits noted.

- **`commitment_request`, `commitment_reminder` and `commitment_final`** (the commitment form's first, second and final attempts):
  - "please fill out this commitment form" links to `{form_link}`.
  - The final attempt's "the boot camp will start tomorrow" stays, because it's sent at S − 1.
  - Suggested subject for all three: "Confirm your seat: coding boot camp starts {start_date}". The originals had none, or "Coding Boot Camp Application - Commitment Form".
- **`pre_course_survey`** (was Pre-Course Survey):
  - "next Tuesday, April 15th at 6:00 pm Pacific" becomes "{start_date} at {start_time}".
  - The survey link becomes `{form_link}`.
  - "a calendar invite from your instructor" becomes "the calendar invite we sent with your confirmation".
- **`instructor_intro`** (was Instructor Introduction):
  - Dates and times become placeholders, signed `{instructor_name}`, with the Zoom link `{meeting_url}`.
  - The optional survey sentence is removed, because the site adds a survey line only while the survey is still outstanding (design §3.4).
- **Forms** (`boot-camp-forms.md`): the commitment, pre-course and post-course headings and questions don't mention veterans and are seeded as written.

## Not seeded, and left as they are
These messages are veteran-specific by design, or outside IDEA-012:
- Incomplete Application, Rejection Message, and Waitlist 1 and 2 (officers) are about veteran review in Intake.
- Participant Feedback (both) and Post-Event Outreach aren't part of a cohort's routine.

If formerly incarcerated applicants need their own Intake emails, such as an incomplete application, that belongs with their verification criteria, not here.

## Questions for Jeff
1. **Partner subject lines.** The drafts drop "for Veterans" and lead with the start date. Many partners are veteran organizations. Do you want to name both groups in the subject ("for veterans and people who have been incarcerated"), or keep the subject neutral as drafted?

**Answer**  Keep the neutral as drafted.

2. **Priority for people who have been incarcerated.** The drafts mention priority only for enlisted veterans. Once the formerly incarcerated criteria are set, should these emails say anything about priority or a waitlist for that group?

**Answer** Out of scope and irrelevant, since there are no criteria to reference. The content of these emails can be changed later regardless.

3. **Separate partner lists.** Reentry organizations may join the partner list. Would you rather send them their own version of the announcement? That would need a tag or segment on Outreach leads, which IDEA-012 doesn't have yet.

**Answer** Unnecessary. Community partners are monolith from Hired Labs' perspective - it doesn't matter which portion of the community served by Hired Labs partners interact with, and nothing about the services are sepcific to either population. Analysis can be done through participants' statuses alone. Tracking partner org focus is useless.

4. **The Discord link.** The original is an invite link (`discord.gg/...`), and those can expire. Is there a permanent invite to put in a `BOOTCAMP_DISCORD_URL` setting?

**Answer** The stable link = https://discord.gg/at8z4NE2ZR there is no `BOOTCAMP_DISCORD_URL`, but it can be added. 