import re
import smtplib
from datetime import date, datetime, time, timedelta
from io import StringIO
from unittest import mock
from zoneinfo import ZoneInfo

from django.contrib.auth.models import User
from django.core import mail as django_mail
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from bootcamp import applicant_forms, calendar, runner, schedule, touchpoints
from bootcamp import mail as bootcamp_mail
from bootcamp import services as bootcamp
from bootcamp.models import (
    BootCampAutomation,
    BootCampSession,
    EmailTemplate,
    FormTemplate,
    Message,
)
from bootcamp.rendering import check, render
from pipeline import mail as pipeline_mail
from pipeline import services
from pipeline.models import Activity, Enrollment, Flow
from pipeline.tests.test_dashboard import person

Kind = FormTemplate.Kind
PACIFIC = ZoneInfo("America/Los_Angeles")
# A Tuesday
START = date(2027, 1, 12)


def at(day, hour=10):
    return datetime.combine(day, time(hour), tzinfo=PACIFIC)


def days(n):
    return timedelta(days=n)


def linked_form_request(body):
    """The form request an email body's form link names.

    Tokens carry a timestamp, so one made again later may differ.
    """
    match = re.search(r"/bootcamp/form/([^/\s)]+)/", body)
    return match and applicant_forms.read_token(match.group(1))[0]


@override_settings(
    BOOTCAMP_AUTOMATION_ENABLED=True,
    DEFAULT_FROM_EMAIL="The HiredLabs Team <info@hiredlabs.org>",
)
class RunnerTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff@example.com", is_staff=True)
        cls.instructor = User.objects.create_user(
            "jordan@example.com", first_name="Jordan", last_name="Rivera"
        )
        cls.flow = Flow.objects.get(slug="boot-camp")
        cls.session = cls.make_session(START)

    @classmethod
    def make_session(cls, start, enabled=True):
        return BootCampSession.objects.create(
            start_date=start,
            end_date=start + days(37),
            meeting_url="https://zoom.us/j/1",
            instructor=cls.instructor,
            applicant_emails_enabled=enabled,
        )

    def clock(self, moment):
        return mock.patch("django.utils.timezone.now", return_value=moment)

    def applicant(self, email="pat@example.com", when=None, **profile):
        with self.clock(when or at(START - days(60))):
            return services.enroll(
                person(email, "Pat", "Vet", **profile), self.flow, None
            )

    def seat(self, enrollment, when, session=None):
        with self.clock(when):
            bootcamp.assign_session(enrollment, session or self.session, self.staff)
        enrollment.refresh_from_db()

    def submit(self, enrollment, kind, when, session=None):
        with self.clock(when):
            form_request = applicant_forms.request_form(
                enrollment, kind, session or self.session
            )
            applicant_forms.submit(form_request, [], False)
        enrollment.refresh_from_db()

    def confirm(self, enrollment, when, session=None):
        self.seat(enrollment, when, session)
        self.submit(enrollment, Kind.COMMITMENT, when, session)

    def run_at(self, when, **kwargs):
        with self.clock(when):
            return runner.run(now=when, **kwargs)

    def daily(self, first, last, hour=10):
        """Run once a day from first to last: {day: [touchpoints sent]}."""
        sent = {}
        day = first
        while day <= last:
            result = self.run_at(at(day, hour))
            self.assertEqual(result.failed, [])
            if result.sent:
                sent[day] = [action.what for action in result.sent]
            day += days(1)
        return sent

    def touchpoints_sent(self, enrollment):
        return sorted(
            Message.objects.filter(enrollment=enrollment).values_list(
                "touchpoint", flat=True
            )
        )

    def email(self, touchpoint, enrollment):
        message = Message.objects.get(enrollment=enrollment, touchpoint=touchpoint)
        return next(m for m in django_mail.outbox if m.subject == message.subject)


class CountdownTest(RunnerTestCase):
    """Someone confirmed today gets exactly the expected emails on each day."""

    def schedule_for(self, confirmed_days_before):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(confirmed_days_before), 9))
        return enrollment, self.daily(
            START - days(confirmed_days_before), START + days(1)
        )

    def test_confirmed_40_days_before(self):
        enrollment, sent = self.schedule_for(40)
        self.assertEqual(
            sent,
            {
                START - days(40): ["confirmation"],
                START - days(28): ["countdown_4w"],
                START - days(14): ["pre_course_info"],
                START - days(10): ["pre_course_survey"],
                START - days(7): ["countdown_1w"],
                START - days(3): ["countdown_3d"],
                START - days(1): ["instructor_intro"],
                START: ["countdown_day"],
            },
        )
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step.title, "Active Student")

    def test_confirmed_20_days_before_skips_four_weeks(self):
        _, sent = self.schedule_for(20)
        self.assertEqual(sent[START - days(20)], ["confirmation"])
        flat = [key for keys in sent.values() for key in keys]
        self.assertNotIn("countdown_4w", flat)
        self.assertEqual(sent[START - days(14)], ["pre_course_info"])

    def test_confirmed_9_days_before_catches_up_one_a_day(self):
        _, sent = self.schedule_for(9)
        self.assertEqual(
            sent,
            {
                START - days(9): ["confirmation", "pre_course_info"],
                START - days(8): ["pre_course_survey"],
                START - days(7): ["countdown_1w"],
                START - days(3): ["countdown_3d"],
                START - days(1): ["instructor_intro"],
                START: ["countdown_day"],
            },
        )

    def test_confirmed_2_days_before(self):
        _, sent = self.schedule_for(2)
        self.assertEqual(
            sent,
            {
                START - days(2): ["confirmation", "pre_course_info"],
                START - days(1): ["pre_course_survey", "instructor_intro"],
                START: ["countdown_day"],
            },
        )

    def test_never_more_than_one_scheduled_email_a_day(self):
        for offset in (40, 20, 9, 2):
            enrollment = self.applicant(f"p{offset}@example.com")
            self.confirm(enrollment, at(START - days(offset), 9))
        self.daily(START - days(40), START)
        per_day = {}
        for message in Message.objects.exclude(touchpoint__in=schedule.EXEMPT):
            key = (message.enrollment_id, message.sent_at.astimezone(PACIFIC).date())
            per_day[key] = per_day.get(key, 0) + 1
        self.assertEqual(max(per_day.values()), 1)

    def test_scheduled_emails_wait_for_send_hours(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 21))
        result = self.run_at(at(START - days(40), 21))
        # The confirmation answers their form, so it goes at once
        self.assertEqual([a.what for a in result.sent], ["confirmation"])
        self.assertEqual(self.run_at(at(START - days(28), 21)).sent, [])
        self.assertEqual(self.run_at(at(START - days(28), 7)).sent, [])
        sent = self.run_at(at(START - days(28), 8)).sent
        self.assertEqual([a.what for a in sent], ["countdown_4w"])

    def test_class_day_email_at_nine(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(1), 9))
        self.run_at(at(START - days(1)))
        result = self.run_at(at(START, 8))
        self.assertNotIn("countdown_day", [a.what for a in result.sent])
        self.assertEqual(result.moved, [])
        result = self.run_at(at(START, 9))
        self.assertEqual([a.what for a in result.sent], ["countdown_day"])
        self.assertEqual([a.what for a in result.moved], ["Active Student"])

    def test_survey_line_only_while_survey_outstanding(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(12), 9))
        self.daily(START - days(12), START - days(3))
        countdown_3d = self.email("countdown_3d", enrollment)
        self.assertIn("pre-course survey", countdown_3d.body)
        form_request = enrollment.bootcamp_form_requests.get(kind=Kind.PRE_COURSE)
        self.assertEqual(linked_form_request(countdown_3d.body), form_request)
        self.submit(enrollment, Kind.PRE_COURSE, at(START - days(2)))
        self.daily(START - days(2), START - days(1))
        intro = self.email("instructor_intro", enrollment)
        self.assertNotIn("pre-course survey", intro.body)
        self.assertIn("Jordan Rivera", intro.body)
        self.assertNotIn("\n\n\n", intro.body)

    def test_pre_course_survey_creates_and_marks_its_request(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(11), 9))
        self.daily(START - days(11), START - days(10))
        form_request = enrollment.bootcamp_form_requests.get(kind=Kind.PRE_COURSE)
        self.assertEqual(form_request.sent_at, at(START - days(10)))
        email = self.email("pre_course_survey", enrollment)
        self.assertEqual(linked_form_request(email.body), form_request)


class CommitmentTest(RunnerTestCase):
    def test_request_reminder_final_and_deadline(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)))
        sent = self.daily(START - days(10), START)
        self.assertEqual(
            sent,
            {
                START - days(10): ["commitment_request"],
                START - days(7): ["commitment_reminder"],
                START - days(1): ["commitment_final"],
            },
        )
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step.title, "Never Committed")
        self.assertFalse(hasattr(enrollment, "bootcamp_seat"))
        self.assertTrue(
            Activity.objects.filter(
                enrollment=enrollment, kind="step_change", to_value="Never Committed"
            ).exists()
        )
        self.assertEqual(self.run_at(at(START + days(1))).sent, [])

    def test_request_moves_them_on_and_marks_the_form_sent(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)))
        self.run_at(at(START - days(10)))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step.title, "Fill out Commitment Form")
        form_request = enrollment.bootcamp_form_requests.get(kind=Kind.COMMITMENT)
        self.assertIsNotNone(form_request.sent_at)
        email = self.email("commitment_request", enrollment)
        self.assertEqual(linked_form_request(email.body), form_request)
        self.assertEqual(email.reply_to, ["info@hiredlabs.org"])
        self.assertTrue(
            Activity.objects.filter(
                enrollment=enrollment, kind="email", actor=None
            ).exists()
        )

    def test_no_second_attempt_when_it_would_fall_on_the_final_day(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(4)))
        sent = self.daily(START - days(4), START - days(1))
        self.assertEqual(
            sent,
            {
                START - days(4): ["commitment_request"],
                START - days(1): ["commitment_final"],
            },
        )

    def test_a_link_staff_already_sent_isnt_sent_again(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)))
        form_request = applicant_forms.request_form(enrollment, Kind.COMMITMENT)
        form_request.sent_at = at(START - days(10), 9)
        form_request.save()
        sent = self.daily(START - days(10), START - days(6))
        self.assertEqual(sent, {START - days(7): ["commitment_reminder"]})

    def test_submitting_a_no_confirms_flags_and_sends_the_invite(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)))
        self.run_at(at(START - days(10)))
        form_request = enrollment.bootcamp_form_requests.get(kind=Kind.COMMITMENT)
        with (
            self.clock(at(START - days(9))),
            self.captureOnCommitCallbacks(execute=True),
        ):
            applicant_forms.submit(form_request, [], flagged=True)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step.title, "Confirmed")
        self.assertTrue(form_request.response.flagged)
        confirmation = self.email("confirmation", enrollment)
        [(filename, content, mimetype)] = confirmation.attachments
        self.assertEqual((filename, mimetype), ("boot-camp.ics", "text/calendar"))
        self.assertIn("UID:" + calendar.uid(self.session), content)
        self.assertIn("calendar.google.com", confirmation.body)
        self.assertEqual(
            confirmation.subject,
            "You're enrolled: coding boot camp starts Tuesday, January 12, 2027",
        )


class EventTest(RunnerTestCase):
    def test_a_seat_sends_the_commitment_form_at_once(self):
        enrollment = self.applicant()
        with (
            self.clock(at(START - days(10), 22)),
            self.captureOnCommitCallbacks(execute=True),
        ):
            bootcamp.assign_session(enrollment, self.session, self.staff)
        self.assertEqual(self.touchpoints_sent(enrollment), ["commitment_request"])

    def test_arriving_on_the_waitlist_sends_the_welcome(self):
        with (
            self.clock(at(START - days(60))),
            self.captureOnCommitCallbacks(execute=True),
        ):
            enrollment = services.enroll(
                person("pat@example.com", "Pat"), self.flow, None
            )
        self.assertEqual(self.touchpoints_sent(enrollment), ["waitlist_welcome"])

    def test_hooks_do_nothing_with_the_switch_off(self):
        with (
            override_settings(BOOTCAMP_AUTOMATION_ENABLED=False),
            self.captureOnCommitCallbacks(execute=True),
        ):
            enrollment = services.enroll(
                person("pat@example.com", "Pat"), self.flow, None
            )
        self.assertEqual(self.touchpoints_sent(enrollment), [])


class WaitlistTest(RunnerTestCase):
    def test_check_in_every_60_days_after_the_last_email(self):
        enrollment = self.applicant(when=at(START - days(200)))
        self.assertEqual(
            [a.what for a in self.run_at(at(START - days(200))).sent],
            ["waitlist_welcome"],
        )
        self.assertEqual(self.run_at(at(START - days(141))).sent, [])
        self.assertEqual(
            [a.what for a in self.run_at(at(START - days(140))).sent],
            ["waitlist_checkin"],
        )
        self.run_at(at(START - days(80)))
        self.assertEqual(
            sorted(
                Message.objects.filter(touchpoint="waitlist_checkin").values_list(
                    "key_suffix", flat=True
                )
            ),
            [1, 2],
        )
        self.assertEqual(
            self.email("waitlist_welcome", enrollment).to, ["pat@example.com"]
        )

    def test_no_welcome_for_people_waitlisted_long_ago(self):
        self.applicant(when=at(START - days(30)))
        self.assertEqual(self.run_at(at(START - days(20))).sent, [])


class AfterTheCourseTest(RunnerTestCase):
    def test_post_course_survey_and_reminders_until_submitted(self):
        end = self.session.end_date
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        self.run_at(at(START - days(40)))
        sent = self.daily(end, end + days(15))
        self.assertEqual(
            sent,
            {
                end + days(1): ["post_course_survey"],
                end + days(4): ["post_course_survey"],
                end + days(8): ["post_course_survey"],
            },
        )
        subjects = list(
            Message.objects.filter(touchpoint="post_course_survey")
            .order_by("key_suffix")
            .values_list("subject", flat=True)
        )
        self.assertFalse(subjects[0].startswith("Reminder"))
        self.assertTrue(subjects[1].startswith("Reminder: "))

        other = self.applicant("sam@example.com")
        self.confirm(other, at(START - days(40), 9))
        self.run_at(at(end + days(1)))
        self.submit(other, Kind.POST_COURSE, at(end + days(2)))
        self.daily(end + days(2), end + days(10))
        self.assertEqual(
            Message.objects.filter(
                enrollment=other, touchpoint="post_course_survey"
            ).count(),
            1,
        )

    def test_dropped_get_the_checkin_and_the_survey_withdrawn_get_nothing(self):
        end = self.session.end_date
        dropped = self.applicant()
        self.confirm(dropped, at(START - days(40), 9))
        withdrawn = self.applicant("wes@example.com")
        self.confirm(withdrawn, at(START - days(40), 9))
        self.run_at(at(START - days(40)))
        with self.clock(at(START - days(5))):
            services.set_status(withdrawn, Enrollment.Status.WITHDRAWN, self.staff)
        with self.clock(at(START + days(5))):
            services.set_status(dropped, Enrollment.Status.DROPPED, self.staff)
        later = self.make_session(START + days(80))
        self.assertEqual(self.run_at(at(START + days(5), 18)).sent, [])
        [action] = self.run_at(at(START + days(6))).sent
        self.assertEqual((action.enrollment, action.what), (dropped, "dropout_checkin"))
        self.assertIn(
            "starts " + applicant_forms.long_date(later.start_date),
            self.email("dropout_checkin", dropped).body,
        )
        sent = self.daily(end, end + days(2))
        self.assertEqual(sent, {end + days(1): ["post_course_survey"]})
        self.assertEqual(self.touchpoints_sent(withdrawn), ["confirmation"])


class ExclusionTest(RunnerTestCase):
    def test_who_gets_nothing(self):
        when = at(START - days(40), 9)
        control = self.applicant("ok@example.com")
        self.confirm(control, when)
        excluded = []
        dnc = self.applicant("dnc@example.com", dnc=True)
        excluded.append(dnc)
        no_email = self.applicant("none@example.com")
        no_email.person.email = ""
        no_email.person.save()
        excluded.append(no_email)
        for status in ("paused", "rejected", "no_show"):
            enrollment = self.applicant(f"{status}@example.com")
            excluded.append(enrollment)
        paused = self.applicant("pause@example.com")
        BootCampAutomation.objects.create(enrollment=paused, paused=True)
        excluded.append(paused)
        switched_off = self.applicant("off@example.com")
        excluded.append(switched_off)
        for enrollment in excluded:
            session = (
                self.make_session(START, enabled=False)
                if enrollment is switched_off
                else None
            )
            self.confirm(enrollment, when, session)
        for status in ("paused", "rejected", "no_show"):
            enrollment = Enrollment.objects.get(person__email=f"{status}@example.com")
            services.set_status(enrollment, status, self.staff, reason="test")
        sent = self.run_at(at(START - days(40)))
        self.assertEqual([a.enrollment for a in sent.sent], [control])
        self.assertEqual(Message.objects.exclude(enrollment=control).count(), 0)

    def test_switched_off_sessions_dont_move_anyone(self):
        session = self.make_session(START, enabled=False)
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)), session)
        result = self.run_at(at(START + days(1)))
        self.assertEqual((result.sent, result.moved), ([], []))

    def test_the_global_switch(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        with override_settings(BOOTCAMP_AUTOMATION_ENABLED=False):
            result = self.run_at(at(START - days(40)))
        self.assertFalse(result.enabled)
        self.assertEqual(django_mail.outbox, [])


class IdempotencyTest(RunnerTestCase):
    def test_two_runs_send_nothing_new(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(9), 9))
        first = self.run_at(at(START - days(9)))
        self.assertEqual(len(first.sent), 2)
        second = self.run_at(at(START - days(9), 11))
        self.assertEqual(second.sent, [])
        self.assertEqual(len(django_mail.outbox), 2)

    def test_a_failed_send_leaves_no_row_and_is_retried(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        with (
            mock.patch(
                "django.core.mail.EmailMultiAlternatives.send",
                side_effect=smtplib.SMTPException("down"),
            ),
            self.assertLogs("bootcamp.runner", "ERROR"),
        ):
            result = self.run_at(at(START - days(40)))
        self.assertEqual([a.what for a in result.failed], ["confirmation"])
        self.assertFalse(Message.objects.exists())
        self.assertFalse(Activity.objects.filter(kind="email").exists())
        result = self.run_at(at(START - days(40), 11))
        self.assertEqual([a.what for a in result.sent], ["confirmation"])

    def test_a_claimed_message_isnt_sent_again(self):
        """Another runner claimed it first."""
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        Message.objects.create(
            enrollment=enrollment, touchpoint="confirmation", session=self.session
        )
        self.assertIsNone(
            bootcamp_mail.send(enrollment, "confirmation", self.session, {})
        )
        self.assertEqual(django_mail.outbox, [])


class CopyTest(TestCase):
    def test_every_applicant_touchpoint_has_valid_copy(self):
        for touchpoint in touchpoints.TOUCHPOINTS:
            if touchpoint.audience != touchpoints.APPLICANT:
                continue
            with self.subTest(touchpoint.key):
                copy = EmailTemplate.objects.get(key=touchpoint.key)
                copy.full_clean()
                for text in (copy.subject, copy.body):
                    self.assertEqual(check(text, touchpoint.placeholders), [])
                email = render(copy.subject, copy.body, touchpoints.SAMPLE_VALUES)
                self.assertNotIn("{", email.text)

    def test_copy_mentions_no_veterans_only_wording(self):
        for copy in EmailTemplate.objects.all():
            if copy.touchpoint.audience == touchpoints.PARTNER:
                self.assertIn("people who have been incarcerated", copy.body)
            else:
                self.assertNotIn("Veteran", copy.body)

    @override_settings(BOOTCAMP_AUTOMATION_ENABLED=True)
    def test_edited_copy_is_used_by_the_next_email(self):
        EmailTemplate.objects.filter(key="confirmation").update(
            subject="See you {start_date}, {first_name}"
        )
        session = BootCampSession.objects.create(
            start_date=START,
            end_date=START + days(37),
            meeting_url="https://zoom.us/j/1",
            applicant_emails_enabled=True,
        )
        enrollment = services.enroll(
            person("pat@example.com", "Pat"), Flow.objects.get(slug="boot-camp"), None
        )
        moment = at(START - days(40))
        with mock.patch("django.utils.timezone.now", return_value=moment):
            bootcamp.assign_session(enrollment, session, None)
            form_request = applicant_forms.request_form(enrollment, Kind.COMMITMENT)
            applicant_forms.submit(form_request, [], False)
            runner.run(now=moment)
        [email] = django_mail.outbox
        self.assertEqual(email.subject, "See you Tuesday, January 12, 2027, Pat")


class CalendarTest(TestCase):
    def setUp(self):
        self.session = BootCampSession.objects.create(
            start_date=START,
            end_date=date(2027, 2, 18),
            meeting_url="https://zoom.us/j/1234567890?pwd=abc,def",
            location_note="Room 4; bring a laptop",
        )

    def lines(self, ics):
        self.assertTrue(ics.endswith("\r\n"))
        raw = ics.split("\r\n")[:-1]
        for line in raw:
            self.assertLessEqual(len(line.encode()), 75)
        return "\r\n".join(raw).replace("\r\n ", "").split("\r\n")

    def test_invite(self):
        ics = calendar.build(self.session, sequence=2, now=at(START - days(30)))
        lines = self.lines(ics)
        event = lines[lines.index("BEGIN:VEVENT") + 1 : lines.index("END:VEVENT")]
        fields = dict(line.split(":", 1) for line in event)
        self.assertEqual(
            fields["UID"], f"bootcamp-session-{self.session.pk}@hiredlabs.org"
        )
        self.assertEqual(fields["SEQUENCE"], "2")
        self.assertEqual(fields["DTSTART;TZID=America/Los_Angeles"], "20270112T180000")
        self.assertEqual(fields["DTEND;TZID=America/Los_Angeles"], "20270112T193000")
        # The end of February 18 Pacific is 07:59:59 UTC the next day
        self.assertEqual(
            fields["RRULE"], "FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20270219T075959Z"
        )
        self.assertEqual(fields["DTSTAMP"], "20261213T180000Z")
        self.assertIn("pwd=abc\\,def", fields["LOCATION"])
        self.assertIn("Room 4\\; bring a laptop", fields["DESCRIPTION"])
        self.assertIn("BEGIN:VTIMEZONE", lines)
        self.assertEqual(lines[0], "BEGIN:VCALENDAR")

    def test_long_lines_fold_without_splitting_characters(self):
        self.session.location_note = "Café " * 40
        lines = self.lines(calendar.build(self.session))
        description = next(line for line in lines if line.startswith("DESCRIPTION"))
        self.assertIn("Café Café", description)

    def test_google_link(self):
        link = calendar.google_link(self.session)
        self.assertIn("dates=20270112T180000%2F20270112T193000", link)
        self.assertIn("ctz=America%2FLos_Angeles", link)


class CommandTest(RunnerTestCase):
    def call(self, *args):
        out = StringIO()
        call_command("send_bootcamp_messages", *args, stdout=out)
        return out.getvalue()

    def test_dry_run_changes_nothing(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)))
        with self.clock(at(START + days(1))):
            out = self.call("--dry-run")
        self.assertIn("would move: Pat Vet", out)
        self.assertIn("Never Committed", out)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step.title, "Send Commitment Form")
        self.assertFalse(Message.objects.exists())

    def test_dry_run_works_with_the_switch_off_and_as_if_enabled(self):
        session = self.make_session(START, enabled=False)
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(10)), session)
        with (
            override_settings(BOOTCAMP_AUTOMATION_ENABLED=False),
            self.clock(at(START - days(10))),
        ):
            self.assertIn("0 email(s) due", self.call("--dry-run"))
            out = self.call("--dry-run", "--as-if-enabled")
            self.assertIn("would send: Pat Vet: Commitment form request", out)
            self.assertIn("automation is off", self.call())
        self.assertFalse(Message.objects.exists())

    def test_one_failure_doesnt_stop_the_others(self):
        for email in ("bad@example.com", "good@example.com"):
            self.confirm(self.applicant(email), at(START - days(40), 9))
        real = pipeline_mail.send_to_person

        def send(person, *args, **kwargs):
            if person.email == "bad@example.com":
                raise smtplib.SMTPException("refused")
            return real(person, *args, **kwargs)

        with (
            self.clock(at(START - days(40))),
            mock.patch.object(pipeline_mail, "send_to_person", side_effect=send),
            self.assertRaisesMessage(CommandError, "refused"),
            self.assertLogs("bootcamp.runner", "ERROR"),
        ):
            self.call()
        self.assertEqual([m.to for m in django_mail.outbox], [["good@example.com"]])

    def test_session_option(self):
        with self.assertRaisesMessage(CommandError, "no session"):
            self.call("--session", "999999")
        other = self.make_session(START + days(70))
        for email, session in (
            ("a@example.com", self.session),
            ("b@example.com", other),
        ):
            self.confirm(self.applicant(email), at(START - days(40), 9), session)
        with self.clock(at(START - days(40))):
            self.call("--session", str(other.pk))
        self.assertEqual([m.to for m in django_mail.outbox], [["b@example.com"]])
