import csv
import io
import shutil
import tempfile
from contextlib import contextmanager

from django.contrib.auth.models import Permission, User
from django.core import mail as django_mail
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils.html import escape

from bootcamp import applicant_forms, attention, panel, runner, schedule, sessions
from bootcamp.models import BootCampAutomation, BootCampSession, FormTemplate, Message
from hlagents import services as hlagents_services
from hlagents.models import Lead
from pipeline import services
from pipeline.models import Activity, Enrollment, Step

from .test_admin import srcdocs
from .test_schedule import START, RunnerTestCase, at, days

Kind = FormTemplate.Kind
MEDIA_ROOT = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(MEDIA_ROOT, ignore_errors=True)


def give_manage_sessions(user):
    user.user_permissions.add(
        Permission.objects.get(
            codename="manage_sessions", content_type__app_label="bootcamp"
        )
    )


def state_for(enrollment, now):
    return runner.load(now, enrollment=enrollment)[0]


class PlanTest(RunnerTestCase):
    def test_confirmed_person_sees_the_countdown_ahead(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        now = at(START - days(40), 10)
        planned = schedule.plan(state_for(enrollment, now), now)
        emails = [(p.what, p.when.date()) for p in planned if not p.move][:8]
        self.assertEqual(
            emails,
            [
                ("confirmation", now.date()),
                ("countdown_4w", START - days(28)),
                ("pre_course_info", START - days(14)),
                ("pre_course_survey", START - days(10)),
                ("countdown_1w", START - days(7)),
                ("countdown_3d", START - days(3)),
                ("instructor_intro", START - days(1)),
                ("countdown_day", START),
            ],
        )
        moves = [(p.what, p.when.date()) for p in planned if p.move]
        self.assertEqual(moves, [(schedule.ACTIVE_STEP, START)])

    def test_plan_matches_what_the_runner_sends(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(20), 9))
        now = at(START - days(20), 10)
        planned = [
            (p.what, p.when.date())
            for p in schedule.plan(state_for(enrollment, now), now)
            if not p.move and p.when.date() <= START
        ]
        sent = self.daily(START - days(20), START, hour=12)
        self.assertEqual(
            planned, [(what, day) for day, whats in sent.items() for what in whats]
        )

    def test_unsubmitted_commitment_ends_at_the_deadline(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(20), 9))
        now = at(START - days(20), 10)
        planned = [
            (p.what, p.when.date(), p.move)
            for p in schedule.plan(state_for(enrollment, now), now)
        ]
        self.assertEqual(
            planned,
            [
                ("commitment_request", now.date(), False),
                ("commitment_reminder", START - days(17), False),
                ("commitment_final", START - days(1), False),
                (schedule.NEVER_COMMITTED_STEP, START, True),
            ],
        )

    def test_plan_changes_nothing(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        state = state_for(enrollment, at(START - days(40), 10))
        schedule.plan(state, at(START - days(40), 10))
        self.assertEqual(state.messages, {})
        self.assertEqual(state.enrollment.current_step.title, "Confirmed")


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class StaffTestCase(RunnerTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        give_manage_sessions(cls.staff)

    def setUp(self):
        self.client.force_login(self.staff)

    @contextmanager
    def clock(self, moment):
        """Also logs in again, so the session is valid at moment and afterwards."""
        with super().clock(moment):
            self.client.force_login(self.staff)
            yield
        self.client.force_login(self.staff)


class SendNowTest(StaffTestCase):
    def test_send_now_then_send_again(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        with self.clock(at(START - days(30))):
            first = panel.send_now(enrollment, "countdown_1w", self.staff)
            again = panel.send_now(enrollment, "countdown_1w", self.staff)
        self.assertEqual((first.key_suffix, again.key_suffix), (0, 1))
        self.assertEqual(first.sent_by, self.staff)
        self.assertEqual(len(django_mail.outbox), 2)
        entry = Activity.objects.filter(kind="email").latest("pk")
        self.assertEqual(entry.actor, self.staff)
        # The schedule counts it as sent, so the countdown doesn't go again
        sent = self.daily(START - days(7), START - days(7))
        self.assertNotIn("countdown_1w", sent.get(START - days(7), []))

    def test_pause_doesnt_stop_send_now(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        panel.set_paused(enrollment, True, self.staff)
        with self.clock(at(START - days(30))):
            panel.send_now(enrollment, "pre_course_info", self.staff)
        self.assertEqual(self.touchpoints_sent(enrollment), ["pre_course_info"])

    def test_refusals(self):
        waiting = self.applicant()
        with self.assertRaisesMessage(ValidationError, "Give them a session first"):
            panel.send_now(waiting, "countdown_1w", self.staff)
        with self.assertRaisesMessage(ValidationError, "can't be sent from here"):
            panel.send_now(waiting, "partner_announcement", self.staff)
        dnc = self.applicant("dnc@example.com", dnc=True)
        with self.assertRaisesMessage(ValidationError, "can't be emailed"):
            panel.send_now(dnc, "waitlist_welcome", self.staff)
        self.assertFalse(Message.objects.exists())

    def test_commitment_request_by_hand_moves_them_on(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(20)))
        with self.clock(at(START - days(20))):
            self.client.post(
                reverse("bootcamp:send_now", args=[enrollment.pk]),
                {"touchpoint": "commitment_request"},
            )
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.current_step.title, "Fill out Commitment Form")
        self.assertEqual(
            Message.objects.get(touchpoint="commitment_request").sent_by, self.staff
        )


class PauseTest(StaffTestCase):
    def test_pause_and_resume(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        url = reverse("bootcamp:pause", args=[enrollment.pk])
        response = self.client.post(url, {"paused": "1", "reason": "Travelling"})
        self.assertContains(response, "Emails paused")
        self.assertContains(response, "Travelling")
        pause = BootCampAutomation.objects.get(enrollment=enrollment)
        self.assertTrue(pause.paused)
        self.assertEqual(pause.paused_by, self.staff)
        self.assertEqual(self.run_at(at(START - days(28))).sent, [])
        self.client.post(url, {"paused": "0"})
        pause.refresh_from_db()
        self.assertFalse(pause.paused)
        notes = list(
            Activity.objects.filter(kind="note", enrollment=enrollment)
            .order_by("pk")
            .values_list("text", flat=True)
        )
        self.assertEqual(
            notes,
            [
                "Paused boot camp emails. Reason: Travelling",
                "Resumed boot camp emails.",
            ],
        )
        sent = [a.what for a in self.run_at(at(START - days(28))).sent]
        self.assertIn("countdown_4w", sent)


class EmailsSectionTest(StaffTestCase):
    def test_panel_and_person_page_list_sent_and_next(self):
        enrollment = self.applicant()
        self.confirm(enrollment, at(START - days(40), 9))
        self.run_at(at(START - days(40), 10))
        subject = Message.objects.get(touchpoint="confirmation").subject
        with self.clock(at(START - days(39))):
            for url in (
                reverse("pipeline:panel", args=[enrollment.person.pk]),
                reverse("staff_person", args=[enrollment.person.pk]) + "?part=flows",
            ):
                response = self.client.get(url)
                self.assertContains(response, "Boot camp emails")
                self.assertContains(response, escape(subject))
                self.assertContains(response, "automatic")
                self.assertContains(response, "Four weeks to go")
                self.assertContains(response, "Send now")


class AttentionTest(StaffTestCase):
    def test_chips_and_filter(self):
        flagged = self.applicant("flag@example.com")
        self.seat(flagged, at(START - days(20)))
        with self.clock(at(START - days(20))):
            form_request = applicant_forms.request_form(flagged, Kind.COMMITMENT)
            applicant_forms.submit(form_request, [], True)
        paused = self.applicant("pause@example.com")
        panel.set_paused(paused, True, self.staff)
        survey = self.applicant("survey@example.com")
        self.confirm(survey, at(START - days(20)))
        fine = self.applicant("fine@example.com")
        rows = list(Enrollment.objects.filter(flow=self.flow).select_related("flow"))
        with self.assertNumQueries(1):
            attention.add_chips(rows, today=START - days(2))
        chips = {
            row.person.email: [label for label, _ in row.bootcamp_chips] for row in rows
        }
        self.assertEqual(
            chips,
            {
                # Submitting confirmed them, and the survey is still to come
                "flag@example.com": ["Check commitment", "Survey outstanding"],
                "pause@example.com": ["Emails paused"],
                "survey@example.com": ["Survey outstanding"],
                "fine@example.com": [],
            },
        )
        # Not yet three days out
        rows = list(Enrollment.objects.filter(pk=survey.pk).select_related("flow"))
        attention.add_chips(rows, today=START - days(4))
        self.assertEqual(rows[0].bootcamp_chips, [])
        with self.clock(at(START - days(2))):
            response = self.client.get(
                reverse("staff"),
                {"tab": "boot-camp", "attention": "1", "view": "table"},
            )
        shown = {row.person.email for row in response.context["rows"]}
        self.assertEqual(
            shown, {"flag@example.com", "pause@example.com", "survey@example.com"}
        )
        self.assertContains(response, "Check commitment")
        self.assertNotIn(fine.person.email, shown)
        # Staff checked the commitment
        applicant_forms.clear_flag(form_request, self.staff)
        rows = list(Enrollment.objects.filter(pk=flagged.pk).select_related("flow"))
        attention.add_chips(rows, today=START - days(2))
        self.assertEqual(
            [label for label, _ in rows[0].bootcamp_chips], ["Survey outstanding"]
        )


class SessionPagesTest(StaffTestCase):
    def test_permission(self):
        url = reverse("bootcamp:sessions")
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
        other = User.objects.create_user("other@example.com", is_staff=True)
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(
            self.client.get(
                reverse("bootcamp:session", args=[self.session.pk])
            ).status_code,
            403,
        )
        self.client.force_login(self.staff)
        response = self.client.get(url)
        self.assertContains(response, self.session.label)
        self.assertContains(response, reverse("bootcamp:sessions"))

    def test_add_a_session(self):
        response = self.client.post(
            reverse("bootcamp:session_new"),
            {
                "start_date": "2027-03-30",
                "class_days": "TU,TH",
                "class_start_time": "18:00",
                "class_end_time": "19:30",
            },
        )
        session = BootCampSession.objects.get(start_date="2027-03-30")
        self.assertRedirects(response, reverse("bootcamp:session", args=[session.pk]))
        self.assertEqual(str(session.end_date), "2027-05-06")
        self.assertFalse(session.applicant_emails_enabled)

    def test_switch_needs_its_details(self):
        session = BootCampSession.objects.create(start_date=START + days(70))
        response = self.client.post(
            reverse("bootcamp:session", args=[session.pk]),
            {
                "start_date": session.start_date.isoformat(),
                "class_days": "TU,TH",
                "class_start_time": "18:00",
                "class_end_time": "19:30",
                "applicant_emails_enabled": "on",
                "partner_outreach_enabled": "on",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Set the Zoom link first.")
        self.assertContains(response, "Upload the flyer first.")
        session.refresh_from_db()
        self.assertFalse(session.applicant_emails_enabled)

    def test_session_page_roster_and_previews(self):
        confirmed = self.applicant("conf@example.com")
        self.confirm(confirmed, at(START - days(40), 9))
        waiting = self.applicant("wait@example.com")
        with self.clock(at(START - days(39))):
            response = self.client.get(
                reverse("bootcamp:session", args=[self.session.pk])
            )
        self.assertEqual(response.status_code, 200)
        roster = response.context["roster"]
        self.assertEqual([row.person.email for row in roster], ["conf@example.com"])
        self.assertTrue(roster[0].commitment.startswith("Submitted"))
        self.assertEqual(roster[0].next_label, "Enrollment confirmation")
        self.assertEqual([e.pk for e in response.context["waitlist"]], [waiting.pk])
        # Every email has a preview, with this session's details
        previews = response.context["previews"]
        self.assertEqual(len(previews), len(sessions.touchpoints.TOUCHPOINTS))
        intro = next(p for p in previews if p.key == "instructor_intro")
        self.assertIn("Jordan Rivera", intro.text)
        self.assertIn("Alex", intro.text)
        self.assertContains(response, "Edit this copy in admin", count=0)
        # Each preview frame holds the whole email body
        frames = srcdocs(response.content.decode())
        self.assertEqual(len(frames), len(previews))
        self.assertIn(
            "Jordan Rivera", frames[[p.key for p in previews].index("instructor_intro")]
        )


class GiveSeatsTest(StaffTestCase):
    def test_priority_first_then_by_date_joined(self):
        later = self.applicant("later@example.com", when=at(START - days(50)))
        earlier = self.applicant("earlier@example.com", when=at(START - days(60)))
        priority = self.applicant("priority@example.com", when=at(START - days(40)))
        step = Step.objects.get(phase__flow=self.flow, title=sessions.PRIORITY_STEP)
        services.move_to_step(priority, step, self.staff)
        for enrollment, day in ((later, 50), (earlier, 60), (priority, 40)):
            User.objects.filter(pk=enrollment.person_id).update(
                date_joined=at(START - days(day))
            )
        confirmed = self.applicant("confirmed@example.com")
        self.confirm(confirmed, at(START - days(40)))
        self.assertEqual(
            [e.person.email for e in sessions.waitlist()],
            ["priority@example.com", "earlier@example.com", "later@example.com"],
        )
        with self.clock(at(START - days(30))):
            response = self.client.post(
                reverse("bootcamp:give_seats", args=[self.session.pk]),
                {"enrollments": [priority.pk, later.pk, confirmed.pk, "x"]},
            )
        self.assertEqual(response.status_code, 302)
        seated = set(self.session.seats.values_list("enrollment_id", flat=True))
        self.assertEqual(seated, {priority.pk, later.pk, confirmed.pk})
        priority.refresh_from_db()
        self.assertEqual(priority.current_step.title, "Send Commitment Form")
        self.assertNotIn(earlier.pk, seated)

    def test_no_seats_in_a_started_session(self):
        enrollment = self.applicant()
        with self.clock(at(START + days(1))):
            response = self.client.post(
                reverse("bootcamp:give_seats", args=[self.session.pk]),
                {"enrollments": [enrollment.pk]},
                follow=True,
            )
        self.assertContains(response, "seats can&#x27;t be given")
        self.assertFalse(self.session.seats.exists())


class SessionUpdateTest(StaffTestCase):
    def post(self, notify, **changes):
        data = {
            "start_date": self.session.start_date.isoformat(),
            "end_date": self.session.end_date.isoformat(),
            "class_days": "TU,TH",
            "class_start_time": "18:00",
            "class_end_time": "19:30",
            "meeting_url": self.session.meeting_url,
            "instructor": self.instructor.pk,
            "applicant_emails_enabled": "on",
        }
        data.update(changes)
        if notify:
            data["notify"] = "1"
        self.instructor.is_staff = True
        self.instructor.save()
        with self.clock(at(START - days(20))):
            return self.client.post(
                reverse("bootcamp:session", args=[self.session.pk]), data
            )

    def test_confirmed_people_get_the_change_and_a_new_invite(self):
        confirmed = self.applicant("conf@example.com")
        self.confirm(confirmed, at(START - days(40), 9))
        seated = self.applicant("seated@example.com")
        self.seat(seated, at(START - days(40), 9))
        django_mail.outbox.clear()
        self.post(True, class_start_time="18:30")
        self.session.refresh_from_db()
        self.assertEqual(self.session.invite_sequence, 1)
        message = Message.objects.get(touchpoint="session_update")
        self.assertEqual(
            (message.enrollment, message.key_suffix, message.sent_by),
            (confirmed, 1, self.staff),
        )
        email = django_mail.outbox[-1]
        self.assertEqual(email.to, ["conf@example.com"])
        self.assertIn(
            "Classes start: 6:30 pm Pacific (was 6:00 pm Pacific)", email.body
        )
        ics = email.attachments[0][1]
        self.assertIn("SEQUENCE:1", ics)
        self.assertIn("T183000", ics)
        # A second change sends again, with the next sequence
        self.post(True, class_start_time="18:15")
        self.assertEqual(
            sorted(
                Message.objects.filter(touchpoint="session_update").values_list(
                    "key_suffix", flat=True
                )
            ),
            [1, 2],
        )

    def test_nothing_sent_unless_ticked_and_changed(self):
        confirmed = self.applicant("conf@example.com")
        self.confirm(confirmed, at(START - days(40), 9))
        self.post(False, class_start_time="18:30")
        # Ticked, but nothing that people are told about changed
        self.post(True, class_start_time="18:30", location_note="")
        self.assertFalse(Message.objects.filter(touchpoint="session_update").exists())

    def test_paused_people_are_skipped(self):
        confirmed = self.applicant("conf@example.com")
        self.confirm(confirmed, at(START - days(40), 9))
        panel.set_paused(confirmed, True, self.staff)
        response = self.post(True, class_start_time="18:30")
        self.assertFalse(Message.objects.filter(touchpoint="session_update").exists())
        self.assertEqual(response.status_code, 302)


@override_settings(MEDIA_ROOT=MEDIA_ROOT, BOOTCAMP_PARTNER_MAX_BOUNCES=3)
class PartnerStatusTest(StaffTestCase):
    def partner(self, email, when, bounces=0):
        with self.clock(when):
            hlagents_services.import_partners({email: bounces}, None)
        return Lead.objects.get(contact_email=email)

    def test_counts(self):
        self.partner("early@example.org", at(START - days(90)))
        self.partner("bounced@example.org", at(START - days(90)), bounces=3)
        with self.clock(at(START - days(30))):
            session = BootCampSession.objects.create(
                start_date=START + days(1),
                flyer=SimpleUploadedFile("f.pdf", b"%PDF-1.4", "application/pdf"),
                partner_outreach_enabled=True,
            )
        self.run_at(at(START - days(30), 11), session=session)
        self.partner("late@example.org", at(START - days(29)))
        status = sessions.partner_status(session, at(START - days(29), 12))
        self.assertEqual(status["count"], 2)
        self.assertEqual(status["left_out"]["bounced"], 1)
        rows = {row.key: row for row in status["touchpoints"]}
        announcement = rows["partner_announcement"]
        self.assertEqual((announcement.sent, announcement.to_go), (1, 0))
        self.assertEqual(
            dict(announcement.skipped), {"added after the announcement": 1}
        )
        self.assertEqual(rows["partner_reminder_2w"].to_go, 2)
        with self.clock(at(START - days(29), 12)):
            response = self.client.get(reverse("bootcamp:session", args=[session.pk]))
        self.assertContains(response, "added after the announcement")
        flyer = self.client.get(reverse("bootcamp:flyer", args=[session.pk]))
        self.assertEqual(flyer["Content-Type"], "application/pdf")


class ExportTest(StaffTestCase):
    def rows(self, what):
        response = self.client.get(
            reverse("bootcamp:export", args=[self.session.pk, what])
        )
        self.assertEqual(response.status_code, 200)
        return list(csv.reader(io.StringIO(response.content.decode())))

    def test_commitment_responses_and_roster(self):
        enrollment = self.applicant()
        self.seat(enrollment, at(START - days(20)))
        with self.clock(at(START - days(20))):
            form_request = applicant_forms.request_form(enrollment, Kind.COMMITMENT)
            answers = [
                {
                    "question_id": 1,
                    "question_text": "Can you attend?",
                    "answer": "Other",
                    "other_text": "Mostly",
                },
                {
                    "question_id": 2,
                    "question_text": "Why?",
                    "answer": "To learn",
                    "other_text": "",
                },
            ]
            applicant_forms.submit(form_request, answers, True)
        rows = self.rows("commitment")
        self.assertEqual(
            rows[0],
            ["Name", "Email", "Submitted", "Flagged", "Can you attend?", "Why?"],
        )
        self.assertEqual(rows[1][1], "pat@example.com")
        self.assertEqual(rows[1][3:], ["yes", "Other: Mostly", "To learn"])
        roster = self.rows("roster")
        self.assertEqual(roster[1][:2], ["Pat Vet", "pat@example.com"])
        self.assertEqual(roster[1][3], "Confirmed")
        self.assertEqual(roster[1][6], "yes")
        self.assertEqual(
            self.rows("pre_course"), [["Name", "Email", "Submitted", "Flagged"]]
        )
        self.assertEqual(
            self.client.get(
                reverse("bootcamp:export", args=[self.session.pk, "nope"])
            ).status_code,
            404,
        )
