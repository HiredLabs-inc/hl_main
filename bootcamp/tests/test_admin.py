from html.parser import HTMLParser

from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from bootcamp import touchpoints
from bootcamp.models import BootCampSession, EmailTemplate


def srcdocs(html) -> list:
    """The srcdoc of each iframe in html, unescaped as a browser reads it."""

    class Frames(HTMLParser):
        found = []

        def handle_starttag(self, tag, attrs):
            if tag == "iframe":
                self.found.append(dict(attrs).get("srcdoc", ""))

    parser = Frames()
    parser.found = []
    parser.feed(html)
    return parser.found


class EmailTemplateAdminTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(
            "admin@example.com", "admin@example.com"
        )
        cls.template, _ = EmailTemplate.objects.update_or_create(
            key="countdown_1w",
            defaults={
                "subject": "One week to go, {first_name}",
                "body": "Class starts {start_date}. Join at [Zoom]({meeting_url}).",
            },
        )

    def setUp(self):
        self.client.force_login(self.admin)
        self.url = reverse(
            "admin:bootcamp_emailtemplate_change", args=[self.template.pk]
        )

    def post(self, **fields):
        return self.client.post(
            self.url,
            {"subject": self.template.subject, "body": self.template.body, **fields},
        )

    def test_change_page_lists_placeholders_and_previews(self):
        response = self.client.get(self.url)
        self.assertContains(response, "{first_name}, {start_date}")
        self.assertContains(response, "One week to go, Alex")
        self.assertContains(response, "Plain text version")
        self.assertContains(response, touchpoints.SAMPLE_VALUES["start_date"])
        # The whole email is in the preview frame, not just its first line
        (frame,) = srcdocs(response.content.decode())
        self.assertIn("Class starts " + touchpoints.SAMPLE_VALUES["start_date"], frame)
        self.assertIn('href="https://zoom.us/j/1234567890"', frame)

    def test_unknown_placeholder_is_refused_and_named(self):
        response = self.post(body="See you {start_day}")
        self.assertContains(response, "Unknown placeholder {start_day}")
        self.template.refresh_from_db()
        self.assertNotIn("start_day", self.template.body)

    def test_save_logs_the_old_copy_and_who(self):
        old_body = self.template.body
        response = self.post(body="New body for {first_name}")
        self.assertEqual(response.status_code, 302)
        self.template.refresh_from_db()
        self.assertEqual(
            (self.template.body, self.template.updated_by),
            ("New body for {first_name}", self.admin),
        )
        entry = LogEntry.objects.get(object_id=str(self.template.pk))
        self.assertEqual(entry.user, self.admin)
        message = entry.get_change_message()
        self.assertIn("Changed body.", message)
        self.assertIn(f"body was: {old_body}", message)
        self.assertNotIn("subject was", message)

    def test_rows_cant_be_deleted(self):
        response = self.client.get(
            reverse("admin:bootcamp_emailtemplate_delete", args=[self.template.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_add_offers_only_keys_without_copy(self):
        self.assertEqual(
            self.client.get(reverse("admin:bootcamp_emailtemplate_add")).status_code,
            403,
        )
        EmailTemplate.objects.filter(key="partner_announcement").delete()
        response = self.client.get(reverse("admin:bootcamp_emailtemplate_add"))
        keys = [
            key for key, _ in response.context["adminform"].form.fields["key"].choices
        ]
        self.assertNotIn("countdown_1w", keys)
        self.assertNotIn("confirmation", keys)
        self.assertIn("partner_announcement", keys)

    def test_model_clean_checks_subject_too(self):
        template = EmailTemplate(key="countdown_1w", subject="{nope}", body="ok")
        with self.assertRaisesMessage(Exception, "Unknown placeholder {nope}"):
            template.full_clean()


class SessionAdminTest(TestCase):
    def test_add_session_fills_end_date(self):
        admin = User.objects.create_superuser("admin@example.com", "admin@example.com")
        self.client.force_login(admin)
        response = self.client.post(
            reverse("admin:bootcamp_bootcampsession_add"),
            {
                "start_date": "2027-01-12",
                "end_date": "",
                "class_days": "TU,TH",
                "class_start_time": "18:00",
                "class_end_time": "19:30",
                "meeting_url": "",
                "location_note": "",
                "instructor": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        session = BootCampSession.objects.get()
        self.assertEqual(str(session.end_date), "2027-02-18")
        self.assertContains(
            self.client.get(reverse("admin:bootcamp_bootcampsession_changelist")),
            "Feb. 18, 2027",
        )
