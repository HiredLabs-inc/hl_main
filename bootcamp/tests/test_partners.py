import re
import shutil
import smtplib
import tempfile
from io import StringIO
from unittest import mock

from django.core import mail as django_mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from bootcamp import partners, runner, touchpoints
from bootcamp.admin import preview
from bootcamp.models import BootCampSession, EmailTemplate, Message
from bootcamp.rendering import check
from hlagents import services as hlagents_services
from hlagents.models import Lead
from pipeline import services
from pipeline.models import Activity, Enrollment, Flow, Step
from pipeline.tests.test_dashboard import person

from .test_schedule import START, at, days

MEDIA_ROOT = tempfile.mkdtemp()
FLYER = b"%PDF-1.4 test flyer"


def tearDownModule():
    shutil.rmtree(MEDIA_ROOT, ignore_errors=True)


@override_settings(
    BOOTCAMP_AUTOMATION_ENABLED=True,
    BOOTCAMP_PARTNER_BATCH=50,
    BOOTCAMP_PARTNER_MAX_BOUNCES=3,
    MEDIA_ROOT=MEDIA_ROOT,
)
class PartnerTestCase(TestCase):
    def clock(self, moment):
        return mock.patch("django.utils.timezone.now", return_value=moment)

    def outreach(self, when, start=START, **fields):
        """A session with partner outreach turned on at when."""
        with self.clock(when):
            return BootCampSession.objects.create(
                start_date=start,
                flyer=SimpleUploadedFile("flyer.pdf", FLYER, "application/pdf"),
                partner_outreach_enabled=True,
                **fields,
            )

    def partner(self, email="org@example.com", when=None, bounces=0):
        with self.clock(when or at(START - days(90))):
            hlagents_services.import_partners({email: bounces}, None)
        return Lead.objects.get(contact_email=email)

    def run_at(self, when, **kwargs):
        with self.clock(when):
            return runner.run(now=when, **kwargs)

    def daily(self, first, last, hour=10):
        """Run once a day from first to last: {days before S: [(email, touchpoint)]}."""
        sent = {}
        day = first
        while day <= last:
            result = self.run_at(at(day, hour))
            self.assertEqual(result.failed, [])
            if result.sent:
                sent[(START - day).days] = [
                    (action.enrollment.lead.contact_email, action.what)
                    for action in result.sent
                ]
            day += days(1)
        return sent


class RecipientTest(PartnerTestCase):
    def test_only_reachable_partners_get_it(self):
        good = self.partner("good@example.com")
        self.partner("bounced@example.com", bounces=3)
        self.partner("twice@example.com", bounces=2)
        opted_out = self.partner("optout@example.com")
        hlagents_services.set_opted_out(opted_out, True, None)
        moved = self.partner("moved@example.com")
        other_step = (
            Step.objects.filter(phase__flow__slug="outreach")
            .exclude(title="Partner")
            .first()
        )
        services.move_to_step(Enrollment.objects.get(lead=moved), other_step, None)
        rejected = self.partner("rejected@example.com")
        hlagents_services.review(rejected, Lead.ReviewStatus.REJECTED, None)
        no_email = self.partner("blank@example.com")
        Lead.objects.filter(pk=no_email.pk).update(contact_email="")
        # An applicant isn't a partner
        services.enroll(
            person("vet@example.com"), Flow.objects.get(slug="boot-camp"), None
        )

        self.outreach(at(START - days(30)))
        self.run_at(at(START - days(30)))
        partner_emails = [m for m in django_mail.outbox if m.attachments]
        self.assertEqual(
            sorted(m.to[0] for m in partner_emails),
            ["good@example.com", "twice@example.com"],
        )
        self.assertEqual(
            sorted(
                Message.objects.filter(touchpoint__in=partners.KEYS).values_list(
                    "enrollment__lead__contact_email", flat=True
                )
            ),
            ["good@example.com", "twice@example.com"],
        )
        activity = Activity.objects.get(lead=good, kind=Activity.Kind.EMAIL)
        self.assertEqual(
            activity.text,
            "Automatic: Free online coding boot camp starting "
            "Tuesday, January 12, 2027",
        )
        self.assertIsNone(activity.actor)
        self.assertEqual(activity.enrollment, Enrollment.objects.get(lead=good))

    def test_the_email(self):
        lead = self.partner()
        session = self.outreach(at(START - days(30)))
        self.run_at(at(START - days(30)))
        [email] = django_mail.outbox
        self.assertEqual(email.to, ["org@example.com"])
        self.assertEqual(email.cc, [])
        self.assertEqual(email.bcc, [])
        self.assertEqual(email.reply_to, ["info@hiredlabs.org"])
        self.assertEqual(
            email.attachments,
            [
                (
                    "2027-01-12 Hired Labs coding boot camp.pdf",
                    FLYER,
                    "application/pdf",
                )
            ],
        )
        link, token = re.search(
            r"Unsubscribe: (\S+/bootcamp/partners/unsubscribe/([^/\s]+)/)", email.body
        ).groups()
        self.assertEqual(partners.read_unsubscribe_token(token), lead)
        html = email.alternatives[0][0]
        self.assertIn(f'href="{link}"', html)
        self.assertIn(reverse("custom_account_signup"), email.body)
        self.assertIn(session.schedule_text, email.body)


class TimingTest(PartnerTestCase):
    def test_announcement_then_two_reminders(self):
        self.partner("early@example.com")
        self.outreach(at(START - days(30)))
        self.partner("late@example.com", when=at(START - days(20)))
        sent = self.daily(START - days(30), START + days(2))
        self.assertEqual(
            sent,
            {
                30: [("early@example.com", "partner_announcement")],
                14: [
                    ("early@example.com", "partner_reminder_2w"),
                    ("late@example.com", "partner_reminder_2w"),
                ],
                7: [
                    ("early@example.com", "partner_reminder_1w"),
                    ("late@example.com", "partner_reminder_1w"),
                ],
            },
        )

    def test_turned_on_late(self):
        cases = {
            # Days before S it's turned on: what's sent, by days before S
            16: {16: ["partner_announcement"], 7: ["partner_reminder_1w"]},
            12: {12: ["partner_announcement"], 7: ["partner_reminder_1w"]},
            10: {10: ["partner_announcement"]},
            3: {3: ["partner_announcement"]},
        }
        for n, expected in cases.items():
            with self.subTest(turned_on=n):
                Message.objects.all().delete()
                BootCampSession.objects.all().delete()
                self.partner()
                self.outreach(at(START - days(n)))
                sent = self.daily(START - days(n), START)
                self.assertEqual(
                    {day: [what for _, what in items] for day, items in sent.items()},
                    expected,
                )

    def test_nothing_on_or_after_the_start(self):
        self.partner()
        self.outreach(at(START, 7))
        self.assertEqual(self.daily(START, START + days(3)), {})

    def test_a_recent_email_for_another_session_holds_a_reminder(self):
        self.partner()
        self.outreach(at(START - days(40)))
        later = self.outreach(at(START - days(40)), start=START + days(3))
        sent = self.daily(START - days(40), START - days(2))
        # Both announcements, a day apart (one email per partner per run)
        self.assertEqual(sent[40], [("org@example.com", "partner_announcement")])
        self.assertEqual(sent[39], [("org@example.com", "partner_announcement")])
        # Later's reminders fall three days after this one's, so they're held
        self.assertEqual(sent[14], [("org@example.com", "partner_reminder_2w")])
        self.assertEqual(sent[7], [("org@example.com", "partner_reminder_1w")])
        self.assertFalse(
            Message.objects.filter(
                session=later, touchpoint__startswith="partner_reminder"
            ).exists()
        )

    def test_reminders_wait_for_send_hours_and_the_announcement_doesnt(self):
        self.partner()
        self.outreach(at(START - days(30), 22))
        self.assertEqual(len(self.run_at(at(START - days(30), 22)).sent), 1)
        self.assertEqual(self.run_at(at(START - days(14), 21)).sent, [])
        self.assertEqual(self.run_at(at(START - days(14), 7)).sent, [])
        [action] = self.run_at(at(START - days(14), 8)).sent
        self.assertEqual(action.what, "partner_reminder_2w")


class BatchTest(PartnerTestCase):
    @override_settings(BOOTCAMP_PARTNER_BATCH=2)
    def test_batches_carry_on_in_the_next_run(self):
        for n in range(5):
            self.partner(f"org{n}@example.com")
        self.outreach(at(START - days(30)))
        counts = [
            len(self.run_at(at(START - days(30), hour)).sent)
            for hour in (9, 10, 11, 12)
        ]
        self.assertEqual(counts, [2, 2, 1, 0])
        self.assertEqual(
            sorted(m.to[0] for m in django_mail.outbox),
            [f"org{n}@example.com" for n in range(5)],
        )

    def test_two_runs_send_nothing_new(self):
        self.partner()
        self.outreach(at(START - days(30)))
        self.assertEqual(len(self.run_at(at(START - days(30))).sent), 1)
        self.assertEqual(self.run_at(at(START - days(30), 11)).sent, [])
        self.assertEqual(len(django_mail.outbox), 1)

    def test_a_failed_send_is_retried_and_doesnt_stop_the_others(self):
        self.partner("bad@example.com")
        self.partner("good@example.com")
        self.outreach(at(START - days(30)))
        real = django_mail.EmailMessage.send

        def send(message, *args, **kwargs):
            if message.to == ["bad@example.com"]:
                raise smtplib.SMTPException("refused")
            return real(message, *args, **kwargs)

        with (
            mock.patch.object(django_mail.EmailMessage, "send", send),
            self.assertLogs("bootcamp.runner", "ERROR"),
        ):
            result = self.run_at(at(START - days(30)))
        self.assertEqual(len(result.sent), 1)
        self.assertEqual(len(result.failed), 1)
        self.assertIn("refused", str(result.failed[0]))
        self.assertEqual(Message.objects.count(), 1)
        self.assertFalse(Activity.objects.filter(text__contains="bad@").exists())
        [action] = self.run_at(at(START - days(30), 11)).sent
        self.assertEqual(action.enrollment.lead.contact_email, "bad@example.com")


class SwitchTest(PartnerTestCase):
    def test_switches(self):
        self.partner()
        session = self.outreach(at(START - days(30)))
        with override_settings(BOOTCAMP_AUTOMATION_ENABLED=False):
            self.assertFalse(self.run_at(at(START - days(30))).enabled)
        BootCampSession.objects.filter(pk=session.pk).update(
            partner_outreach_enabled=False
        )
        self.assertEqual(self.run_at(at(START - days(30))).sent, [])
        self.assertEqual(django_mail.outbox, [])

    def test_applicant_events_dont_send_partner_emails(self):
        self.partner()
        self.outreach(at(START - days(30)))
        enrollment = services.enroll(
            person("vet@example.com"), Flow.objects.get(slug="boot-camp"), None
        )
        result = self.run_at(at(START - days(30)), enrollment=enrollment)
        self.assertNotIn("partner_announcement", [a.what for a in result.sent])

    def test_turning_it_on_sends_the_announcement_at_once(self):
        self.partner()
        moment = at(START - days(30), 21)
        with self.clock(moment):
            session = BootCampSession.objects.create(
                start_date=START,
                flyer=SimpleUploadedFile("flyer.pdf", FLYER, "application/pdf"),
            )
            self.assertIsNone(session.partner_outreach_started_at)
            with self.captureOnCommitCallbacks(execute=True):
                session.partner_outreach_enabled = True
                session.save()
        self.assertEqual(session.partner_outreach_started_at, moment)
        self.assertEqual(len(django_mail.outbox), 1)
        # Saving again doesn't restart it
        with self.clock(moment + days(1)):
            session.save()
        session.refresh_from_db()
        self.assertEqual(session.partner_outreach_started_at, moment)

    def test_dry_run_lists_and_sends_nothing(self):
        self.partner()
        with self.clock(at(START - days(30))):
            BootCampSession.objects.create(
                start_date=START,
                flyer=SimpleUploadedFile("flyer.pdf", FLYER, "application/pdf"),
            )
            out = StringIO()
            call_command(
                "send_bootcamp_messages", "--dry-run", "--as-if-enabled", stdout=out
            )
        self.assertIn(
            "would send: org@example.com: Partner announcement (Starts Jan 12, 2027)",
            out.getvalue(),
        )
        self.assertEqual(django_mail.outbox, [])
        self.assertFalse(Message.objects.exists())

    def test_command_fails_when_a_partner_email_fails(self):
        self.partner()
        self.outreach(at(START - days(30)))
        with (
            self.clock(at(START - days(30))),
            mock.patch.object(
                partners, "flyer", side_effect=FileNotFoundError("no flyer")
            ),
            self.assertRaisesMessage(CommandError, "no flyer"),
            self.assertLogs("bootcamp.runner", "ERROR"),
        ):
            call_command("send_bootcamp_messages", stdout=StringIO())
        self.assertFalse(Message.objects.exists())


class UnsubscribeTest(PartnerTestCase):
    def url(self, token):
        return reverse("bootcamp:unsubscribe", args=[token])

    def test_confirm_then_unsubscribe(self):
        lead = self.partner()
        url = self.url(partners.unsubscribe_token(lead))
        response = self.client.get(url)
        self.assertContains(response, "Unsubscribe from boot camp announcements?")
        lead.refresh_from_db()
        self.assertIsNone(lead.opted_out_at)

        response = self.client.post(url)
        self.assertContains(response, "You're unsubscribed")
        lead.refresh_from_db()
        self.assertIsNotNone(lead.opted_out_at)
        self.assertTrue(
            Activity.objects.filter(
                lead=lead, kind=Activity.Kind.OPT_OUT, actor=None
            ).exists()
        )
        self.assertContains(self.client.get(url), "You're unsubscribed")

        self.outreach(at(START - days(30)))
        self.assertEqual(self.run_at(at(START - days(30))).sent, [])

    def test_bad_tokens_are_refused(self):
        lead = self.partner()
        token = partners.unsubscribe_token(lead)
        funding = Lead.objects.create(kind=Lead.Kind.FUNDING, dedupe_key="fund")
        for bad in (
            token[:-2] + "xx",
            "nonsense",
            partners.unsubscribe_token(funding),
        ):
            with self.subTest(bad):
                response = self.client.post(self.url(bad))
                self.assertEqual(response.status_code, 404)
                self.assertContains(response, "This link doesn't work", status_code=404)
        lead.refresh_from_db()
        self.assertIsNone(lead.opted_out_at)


class PartnerCopyTest(TestCase):
    def test_every_partner_touchpoint_has_valid_copy(self):
        for touchpoint in touchpoints.TOUCHPOINTS:
            if touchpoint.audience != touchpoints.PARTNER:
                continue
            with self.subTest(touchpoint.key):
                copy = EmailTemplate.objects.get(key=touchpoint.key)
                copy.full_clean()
                for text in (copy.subject, copy.body):
                    self.assertEqual(check(text, touchpoint.placeholders), [])
                email = preview(copy)
                self.assertNotIn("{", email.text)
                self.assertIn("Unsubscribe", email.text)
                self.assertIn("{start_date}", copy.subject)
