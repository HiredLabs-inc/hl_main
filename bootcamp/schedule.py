"""When each applicant email is due. Pure functions over one enrollment's
state, so the schedule can be read and tested without a database; the runner
loads the state and does the sending.

S is the session's start date and E its end date. Dates are Pacific.
"""

from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

from django.utils import timezone

from pipeline.models import Enrollment

from .models import FormTemplate
from .services import AWAITING_STEP, COMMITMENT_STEP, CONFIRMED_STEP

Kind = FormTemplate.Kind
Status = Enrollment.Status

ACTIVE_STEP = "Active Student"
NEVER_COMMITTED_STEP = "Never Committed"

# Scheduled emails go out only in these hours, Pacific (8 am to 7 pm)
SEND_HOURS = range(8, 20)
DAY_START = time(8, 0)
COUNTDOWN_DAY_AT = time(9, 0)

# Sent whatever the hour, because they answer something the person or staff did
EVENT = {"waitlist_welcome", "commitment_request", "confirmation", "session_update"}
# Not held back by the one-a-day limit, because they're expected or time-critical
EXEMPT = {
    "confirmation",
    "session_update",
    "commitment_final",
    "instructor_intro",
    "countdown_day",
}
# The only emails an ended enrollment can get
AFTER_ENDING = {"post_course_survey", "dropout_checkin"}
# Statuses that get no emails (the post-course survey skips only withdrawn)
NO_EMAIL_STATUSES = {Status.PAUSED, Status.REJECTED, Status.NO_SHOW}

WELCOME_WITHIN = timedelta(days=7)
CHECKIN_EVERY = timedelta(days=60)
REMINDER_AFTER = 3
POST_COURSE_DAYS = (1, 4, 8)
POST_COURSE_UNTIL = 14
DROPOUT_UNTIL = 7


@dataclass(frozen=True)
class Countdown:
    """An email to confirmed people, days_before S. A countdown whose day had
    passed when they were confirmed is skipped; a catch-up one is still sent,
    until S. Each is sent for up to `late` days after its day, in case the job
    or the one-a-day limit held it back."""

    key: str
    days_before: int
    catch_up: bool = False
    late: int = 2
    at: time = DAY_START


COUNTDOWNS = [
    Countdown("countdown_4w", 28),
    Countdown("pre_course_info", 14, catch_up=True),
    Countdown("pre_course_survey", 10, catch_up=True),
    Countdown("countdown_1w", 7),
    Countdown("countdown_3d", 3),
    Countdown("instructor_intro", 1, late=0),
    Countdown("countdown_day", 0, late=0, at=COUNTDOWN_DAY_AT),
]

# The form whose link a touchpoint carries
FORM_KIND = {
    "commitment_request": Kind.COMMITMENT,
    "commitment_reminder": Kind.COMMITMENT,
    "commitment_final": Kind.COMMITMENT,
    "pre_course_survey": Kind.PRE_COURSE,
    "post_course_survey": Kind.POST_COURSE,
}


@dataclass
class State:
    """What the schedule needs to know about one Boot Camp enrollment"""

    enrollment: object
    reachable: bool
    paused: bool
    # Their seat's session, or None on the waitlist
    session: object = None
    seated_at: datetime = None
    # (kind, session id) -> FormRequest
    requests: dict = field(default_factory=dict)
    # (touchpoint, session id, key_suffix) -> Message
    messages: dict = field(default_factory=dict)

    @property
    def step(self) -> str:
        return self.enrollment.current_step.title

    def request(self, kind, session=None):
        session = session or self.session
        return self.requests.get((kind, session.pk if session else None))

    def sent(self, touchpoint, session=None, key_suffix=0):
        return self.messages.get(
            (touchpoint, session.pk if session else None, key_suffix)
        )

    def submitted(self, kind) -> bool:
        form_request = self.request(kind)
        return bool(form_request and form_request.submitted_at)


@dataclass(frozen=True)
class Due:
    touchpoint: str
    session: object
    # When it became due, for oldest-first ordering
    since: datetime
    key_suffix: int = 0

    @property
    def exempt(self) -> bool:
        return self.touchpoint in EXEMPT

    @property
    def event(self) -> bool:
        return self.touchpoint in EVENT


@dataclass(frozen=True)
class Move:
    """A step change the schedule makes: the commitment deadline, or the start"""

    step: str
    session: object
    # Take away the seat too (the commitment deadline)
    unseat: bool = False


def at(day: date, clock: time = DAY_START) -> datetime:
    return timezone.make_aware(datetime.combine(day, clock))


def local_day(moment: datetime) -> date:
    return timezone.localdate(moment)


def ready(session) -> bool:
    """The session has the details applicant emails need"""
    return session is not None and not session.applicant_emails_missing()


def is_waitlisted(state: State) -> bool:
    """Open, without a seat, and not past the commitment steps"""
    enrollment = state.enrollment
    return (
        state.session is None
        and not enrollment.is_ended
        and not enrollment.current_step.completes_flow
        and state.step not in (CONFIRMED_STEP, ACTIVE_STEP)
    )


def is_confirmed(state: State) -> bool:
    return state.session is not None and state.step in (CONFIRMED_STEP, ACTIVE_STEP)


def took_part(state: State) -> bool:
    """Confirmed in their session at some point: they committed, or got to
    Confirmed or later"""
    return state.session is not None and (
        state.submitted(Kind.COMMITMENT)
        or is_confirmed(state)
        or state.enrollment.current_step.completes_flow
    )


def requested_at(state: State, touchpoint: str):
    """When a form's link was first emailed: by the schedule, or by staff"""
    message = state.sent(touchpoint, state.session)
    if message is not None:
        return message.sent_at
    form_request = state.request(FORM_KIND[touchpoint])
    return form_request.sent_at if form_request else None


def last_email_at(state: State) -> datetime:
    sent = [message.sent_at for message in state.messages.values()]
    return max(sent + [state.enrollment.created_at])


def _waitlist(state: State, now: datetime) -> list:
    if not is_waitlisted(state):
        return []
    created = state.enrollment.created_at
    if state.sent("waitlist_welcome") is None and now - created <= WELCOME_WITHIN:
        return [Due("waitlist_welcome", None, created)]
    since = last_email_at(state) + CHECKIN_EVERY
    if now < since:
        return []
    checkins = [
        suffix
        for (touchpoint, _, suffix) in state.messages
        if touchpoint == "waitlist_checkin"
    ]
    return [Due("waitlist_checkin", None, since, max(checkins, default=0) + 1)]


def _commitment(state: State, today: date):
    """Due emails and moves for someone seated who hasn't committed yet"""
    session = state.session
    start = session.start_date
    if state.step not in (COMMITMENT_STEP, AWAITING_STEP) or state.submitted(
        Kind.COMMITMENT
    ):
        return [], []
    if today >= start:
        return [], [Move(NEVER_COMMITTED_STEP, session, unseat=True)]
    asked = requested_at(state, "commitment_request")
    if asked is None:
        return [Due("commitment_request", session, state.seated_at)], []
    final_day = start - timedelta(days=1)
    if today >= final_day:
        if state.sent("commitment_final", session) is None:
            return [Due("commitment_final", session, at(final_day))], []
        return [], []
    reminder_day = local_day(asked) + timedelta(days=REMINDER_AFTER)
    if (
        reminder_day < final_day
        and today >= reminder_day
        and state.sent("commitment_reminder", session) is None
    ):
        return [Due("commitment_reminder", session, at(reminder_day))], []
    return [], []


def confirmed_on(state: State) -> date:
    commitment = state.request(Kind.COMMITMENT)
    if commitment and commitment.submitted_at:
        return local_day(commitment.submitted_at)
    return local_day(state.enrollment.step_entered_at)


def _confirmed(state: State, now: datetime, today: date):
    """Due emails and moves for someone confirmed in their session"""
    if not is_confirmed(state):
        return [], []
    session = state.session
    start, end = session.start_date, session.end_date
    due, moves = [], []
    commitment = state.request(Kind.COMMITMENT)
    if (
        commitment
        and commitment.submitted_at
        and today <= end
        and state.sent("confirmation", session) is None
    ):
        due.append(Due("confirmation", session, commitment.submitted_at))
    since_confirmed = confirmed_on(state)
    for countdown in COUNTDOWNS:
        day = start - timedelta(days=countdown.days_before)
        if state.sent(countdown.key, session) is not None or now < at(
            day, countdown.at
        ):
            continue
        if countdown.key in FORM_KIND and requested_at(state, countdown.key):
            continue
        if countdown.catch_up:
            if today >= start:
                continue
        elif day < since_confirmed or today > day + timedelta(days=countdown.late):
            continue
        due.append(Due(countdown.key, session, at(day, countdown.at)))
    if state.step == CONFIRMED_STEP and now >= at(start, COUNTDOWN_DAY_AT):
        moves.append(Move(ACTIVE_STEP, session))
    return due, moves


def _post_course(state: State, today: date) -> list:
    session = state.session
    if (
        session is None
        or state.enrollment.status == Status.WITHDRAWN
        or not took_part(state)
        or state.submitted(Kind.POST_COURSE)
    ):
        return []
    end = session.end_date
    if today > end + timedelta(days=POST_COURSE_UNTIL):
        return []
    for suffix, days in enumerate(POST_COURSE_DAYS):
        day = end + timedelta(days=days)
        if today < day:
            return []
        if suffix == 0 and requested_at(state, "post_course_survey"):
            continue
        if state.sent("post_course_survey", session, suffix) is None:
            return [Due("post_course_survey", session, at(day), suffix)]
    return []


def _dropout(state: State, today: date) -> list:
    enrollment = state.enrollment
    if enrollment.status != Status.DROPPED or enrollment.ended_at is None:
        return []
    day = local_day(enrollment.ended_at) + timedelta(days=1)
    if not day <= today <= day + timedelta(days=DROPOUT_UNTIL):
        return []
    if state.sent("dropout_checkin", state.session) is not None:
        return []
    return [Due("dropout_checkin", state.session, at(day))]


def due(state: State, now: datetime):
    """(emails due, steps to move to) for this enrollment now, before the
    rules about who gets nothing and how many a day"""
    today = local_day(now)
    emails, moves = _waitlist(state, now), []
    if ready(state.session):
        if not state.enrollment.is_ended:
            for part in (_commitment(state, today), _confirmed(state, now, today)):
                emails += part[0]
                moves += part[1]
        emails += _post_course(state, today)
    emails += _dropout(state, today)
    return emails, moves


def blocked(state: State, item: Due) -> bool:
    """This person gets nothing for this touchpoint"""
    enrollment = state.enrollment
    if not state.reachable or state.paused:
        return True
    if item.touchpoint == "post_course_survey":
        if enrollment.status == Status.WITHDRAWN:
            return True
    elif enrollment.status in NO_EMAIL_STATUSES:
        return True
    if enrollment.is_ended and item.touchpoint not in AFTER_ENDING:
        return True
    return item.session is not None and not item.session.applicant_emails_enabled


def can_move(state: State, move: Move) -> bool:
    return (
        state.enrollment.status == Status.ACTIVE
        and move.session.applicant_emails_enabled
    )


def in_send_hours(now: datetime) -> bool:
    return timezone.localtime(now).hour in SEND_HOURS


def sent_today(state: State, now: datetime) -> int:
    """Emails held to the one-a-day limit already sent today"""
    today = local_day(now)
    return sum(
        1
        for (touchpoint, _, _), message in state.messages.items()
        if touchpoint not in EXEMPT and local_day(message.sent_at) == today
    )


def pick(state: State, items: list, now: datetime) -> list:
    """The emails to send now, in order: every exempt one, and at most one
    other a day (the oldest), with scheduled ones only in send hours"""
    if not in_send_hours(now):
        items = [item for item in items if item.event]
    items = sorted(items, key=lambda item: item.since)
    chosen = [item for item in items if item.exempt]
    others = [item for item in items if not item.exempt]
    if others and not sent_today(state, now):
        chosen.append(others[0])
    # Replies to what they did first, so the confirmation leads
    return sorted(chosen, key=lambda item: (not item.event, item.since))


# How far ahead plan looks, and the hour of each day it checks
PLAN_DAYS = 120
PLAN_AT = time(12, 0)


@dataclass(frozen=True)
class Planned:
    """An email the schedule will send, or a step it will move them to"""

    what: str  # the touchpoint key, or the step title for a move
    when: datetime
    session: object
    key_suffix: int = 0
    move: bool = False


class _Projected:
    """An enrollment whose step can change while plan looks ahead, leaving the
    real one alone"""

    def __init__(self, enrollment):
        self._enrollment = enrollment
        self.current_step = enrollment.current_step

    def __getattr__(self, name):
        return getattr(self._enrollment, name)


def plan(state: State, now: datetime, limit: int = None) -> list:
    """What the schedule will send and move, in order, if nothing else changes:
    no form is submitted and staff change nothing. It checks now, then midday
    on each day ahead. The rules about who gets nothing are left to the caller,
    which says why nothing will go."""
    projected = _Projected(state.enrollment)
    state = replace(state, enrollment=projected, messages=dict(state.messages))
    today = local_day(now)
    moments = [now] + [
        moment
        for moment in (
            at(today + timedelta(days=n), PLAN_AT) for n in range(PLAN_DAYS + 1)
        )
        if moment > now
    ]
    planned = []
    for moment in moments:
        emails, moves = due(state, moment)
        for item in pick(state, emails, moment):
            planned.append(
                Planned(item.touchpoint, moment, item.session, item.key_suffix)
            )
            key = (item.touchpoint, getattr(item.session, "pk", None), item.key_suffix)
            state.messages[key] = SimpleNamespace(sent_at=moment)
        for move in moves:
            planned.append(Planned(move.step, moment, move.session, move=True))
            if move.unseat:
                return planned[:limit] if limit else planned
            projected.current_step = SimpleNamespace(
                title=move.step, completes_flow=False
            )
        if limit and len(planned) >= limit:
            return planned[:limit]
    return planned
