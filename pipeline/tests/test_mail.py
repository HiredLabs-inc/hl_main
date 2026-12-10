from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings

from pipeline import mail as pipeline_mail
from pipeline import services
from pipeline.models import Activity, Flow
from pipeline.tests.test_dashboard import person


@override_settings(DEFAULT_FROM_EMAIL="The HiredLabs Team <info@hiredlabs.org>")
class SendToPersonTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.person = person("pat@example.com", "Pat")
        cls.enrollment = services.enroll(
            cls.person, Flow.objects.get(slug="boot-camp"), None
        )

    def send(self, who=None, **kwargs):
        return pipeline_mail.send_to_person(
            who or self.person,
            "Your boot camp",
            "Hello",
            enrollment=self.enrollment,
            **kwargs,
        )

    def test_sends_and_records_as_automatic(self):
        activity = self.send(
            html="<p>Hello</p>",
            attachments=[("boot-camp.ics", "BEGIN:VCALENDAR", "text/calendar")],
            reply_to="info@hiredlabs.org",
        )
        [message] = mail.outbox
        self.assertEqual(message.to, ["pat@example.com"])
        self.assertEqual(message.from_email, "The HiredLabs Team <info@hiredlabs.org>")
        self.assertEqual(message.reply_to, ["info@hiredlabs.org"])
        self.assertEqual(message.alternatives, [("<p>Hello</p>", "text/html")])
        self.assertEqual(message.attachments[0][0], "boot-camp.ics")
        self.assertEqual(
            (activity.kind, activity.text, activity.actor, activity.enrollment),
            ("email", "Automatic: Your boot camp", None, self.enrollment),
        )

    def test_sent_by_staff_is_recorded_as_theirs(self):
        staff = User.objects.create_user("staff@example.com", is_staff=True)
        activity = self.send(actor=staff)
        self.assertEqual((activity.text, activity.actor), ("Your boot camp", staff))

    def test_do_not_contact_and_no_address_get_nothing(self):
        dnc = person("dnc@example.com", dnc=True)
        no_address = User.objects.create_user("noaddress")
        no_profile = User.objects.create_user("plain", "plain@example.com")
        self.assertIsNone(self.send(dnc))
        self.assertIsNone(self.send(no_address))
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(Activity.objects.filter(kind="email").exists())
        self.assertIsNotNone(self.send(no_profile))

    def test_failed_send_records_nothing(self):
        with (
            override_settings(EMAIL_BACKEND="pipeline.tests.test_mail.FailingBackend"),
            self.assertRaises(OSError),
        ):
            self.send()
        self.assertFalse(Activity.objects.filter(kind="email").exists())


class FailingBackend:
    def __init__(self, *args, **kwargs):
        pass

    def send_messages(self, messages):
        raise OSError("SMTP down")
