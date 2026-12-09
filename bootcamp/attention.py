"""The Boot Camp tab's chips, for people staff should look at: a flagged
commitment, a pre-course survey still outstanding near the start, and paused
emails. The same conditions drive the Needs attention filter."""

from datetime import timedelta

from django.db.models import BooleanField, Case, Exists, OuterRef, Q, Value, When
from django.utils import timezone

from .models import FormRequest, FormResponse, FormTemplate
from .schedule import ACTIVE_STEP
from .services import CONFIRMED_STEP, is_boot_camp

# The pre-course survey counts as outstanding from this many days before S
SURVEY_FROM_DAYS = 3

CHIPS = [
    ("bc_check", "Check commitment", "staff-badge-bad"),
    ("bc_survey", "Survey outstanding", "staff-badge-warn"),
    ("bc_paused", "Emails paused", "staff-badge-plain"),
]


def _flag(condition):
    return Case(
        When(condition, then=Value(True)),
        default=Value(False),
        output_field=BooleanField(),
    )


def annotate(qs, today=None):
    """qs (Enrollments) with bc_check, bc_survey and bc_paused, for their seat's
    session"""
    today = today or timezone.localdate()
    seat_session = OuterRef("bootcamp_seat__session")
    flagged = FormResponse.objects.filter(
        request__enrollment=OuterRef("pk"),
        request__session=seat_session,
        request__kind=FormTemplate.Kind.COMMITMENT,
        flagged=True,
    )
    survey_done = FormRequest.objects.filter(
        enrollment=OuterRef("pk"),
        session=seat_session,
        kind=FormTemplate.Kind.PRE_COURSE,
        submitted_at__isnull=False,
    )
    survey_due = Q(
        bootcamp_seat__session__start_date__gte=today,
        bootcamp_seat__session__start_date__lte=today
        + timedelta(days=SURVEY_FROM_DAYS),
        current_step__title__in=(CONFIRMED_STEP, ACTIVE_STEP),
    ) & ~Exists(survey_done)
    return qs.annotate(
        bc_check=_flag(Exists(flagged)),
        bc_survey=_flag(survey_due),
        bc_paused=_flag(Q(bootcamp_automation__paused=True)),
    )


def needs_attention(qs, today=None):
    """Only enrollments with a chip"""
    return annotate(qs, today).filter(
        Q(bc_check=True) | Q(bc_survey=True) | Q(bc_paused=True)
    )


def add_chips(rows, today=None):
    """Set bootcamp_chips ([(label, css class)]) on each Boot Camp row, in one
    query"""
    rows = [row for row in rows if is_boot_camp(row)]
    if not rows:
        return
    from pipeline.models import Enrollment

    found = {
        values[0]: values[1:]
        for values in annotate(
            Enrollment.objects.filter(pk__in=[row.pk for row in rows]), today
        ).values_list("pk", *(name for name, _, _ in CHIPS))
    }
    for row in rows:
        flags = found.get(row.pk, ())
        row.bootcamp_chips = [
            (label, css)
            for (_, label, css), on in zip(CHIPS, flags, strict=False)
            if on
        ]
