"""Every boot camp email, with the placeholders its copy may use
(IDEA-012). When each one is sent
is decided in bootcamp/schedule.py; this module only names them, so the copy
can be edited and checked in admin."""

from dataclasses import dataclass

APPLICANT = "applicant"
PARTNER = "partner"

# Placeholders every applicant email may use: the person and their session
SESSION = (
    "first_name",
    "start_date",
    "end_date",
    "schedule",
    "start_time",
    "meeting_url",
    "location_note",
    "instructor_name",
)


@dataclass(frozen=True)
class Touchpoint:
    key: str
    label: str
    audience: str
    placeholders: tuple


TOUCHPOINTS = [
    Touchpoint(
        "waitlist_welcome",
        "Waitlist welcome",
        APPLICANT,
        ("first_name", "next_session", "discord_url"),
    ),
    Touchpoint(
        "waitlist_checkin",
        "Waitlist check-in",
        APPLICANT,
        ("first_name", "next_session", "discord_url"),
    ),
    Touchpoint(
        "commitment_request",
        "Commitment form request",
        APPLICANT,
        SESSION + ("form_link",),
    ),
    Touchpoint(
        "commitment_reminder",
        "Commitment form reminder",
        APPLICANT,
        SESSION + ("form_link",),
    ),
    Touchpoint(
        "commitment_final",
        "Commitment form final reminder",
        APPLICANT,
        SESSION + ("form_link",),
    ),
    Touchpoint(
        "confirmation",
        "Enrollment confirmation",
        APPLICANT,
        SESSION + ("calendar_link",),
    ),
    Touchpoint("countdown_4w", "Four weeks to go", APPLICANT, SESSION),
    Touchpoint("pre_course_info", "Pre-course information", APPLICANT, SESSION),
    Touchpoint(
        "pre_course_survey", "Pre-course survey", APPLICANT, SESSION + ("form_link",)
    ),
    Touchpoint("countdown_1w", "One week to go", APPLICANT, SESSION),
    Touchpoint(
        "countdown_3d", "Three days to go", APPLICANT, SESSION + ("survey_line",)
    ),
    Touchpoint(
        "instructor_intro",
        "Instructor introduction",
        APPLICANT,
        SESSION + ("survey_line",),
    ),
    Touchpoint("countdown_day", "Class starts today", APPLICANT, SESSION),
    Touchpoint(
        "post_course_survey", "Post-course survey", APPLICANT, SESSION + ("form_link",)
    ),
    Touchpoint(
        "dropout_checkin",
        "Drop-out check-in",
        APPLICANT,
        SESSION + ("next_session", "discord_url"),
    ),
    Touchpoint(
        "session_update",
        "Session details changed",
        APPLICANT,
        SESSION + ("changes", "calendar_link"),
    ),
    Touchpoint(
        "partner_announcement",
        "Partner announcement",
        PARTNER,
        ("start_date", "end_date", "schedule", "start_time", "signup_url"),
    ),
    Touchpoint(
        "partner_reminder_2w",
        "Partner reminder, two weeks before",
        PARTNER,
        ("start_date", "end_date", "schedule", "start_time", "signup_url"),
    ),
    Touchpoint(
        "partner_reminder_1w",
        "Partner reminder, one week before",
        PARTNER,
        ("start_date", "end_date", "schedule", "start_time", "signup_url"),
    ),
]

BY_KEY = {touchpoint.key: touchpoint for touchpoint in TOUCHPOINTS}
CHOICES = [(touchpoint.key, touchpoint.label) for touchpoint in TOUCHPOINTS]

# Values the admin preview fills in for each placeholder
SAMPLE_VALUES = {
    "first_name": "Alex",
    "start_date": "Tuesday, January 12, 2027",
    "end_date": "Thursday, February 18, 2027",
    "schedule": "Tuesdays and Thursdays, 6:00–7:30 pm Pacific",
    "start_time": "6:00 pm Pacific",
    "meeting_url": "https://zoom.us/j/1234567890",
    "location_note": "",
    "instructor_name": "Jordan Rivera",
    "form_link": "https://hiredlabs.org/bootcamp/form/sample/",
    "next_session": "Tuesday, March 30, 2027",
    "discord_url": "https://discord.gg/at8z4NE2ZR",
    "signup_url": "https://hiredlabs.org/signup/",
    "changes": "- Classes now start at 6:30 pm Pacific.",
    "survey_line": "If you haven't yet, please fill out the [pre-course survey]"
    "(https://hiredlabs.org/bootcamp/form/sample/) so we can learn about your "
    "goals for the course.",
    "calendar_link": "https://calendar.google.com/calendar/render?action=TEMPLATE",
}
