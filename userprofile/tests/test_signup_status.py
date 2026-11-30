"""IDEA-011 S2: the signup form's status and services, and the rules that go
with them (design §3.2)."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from userprofile.forms import ProfileForm
from userprofile.models import Profile

from .test_onboarding import verified_user

STATUSES = {
    "veteran": (True, False),
    "formerly_incarcerated": (False, True),
    "both": (True, True),
}
SERVICES = {
    "resume": {"wants_resume_job_search": "on"},
    "boot_camp": {"wants_boot_camp": "on"},
    "both": {"wants_resume_job_search": "on", "wants_boot_camp": "on"},
}
VETERAN_DATA = {
    "service_branch": "ARMY",
    "military_specialiaty": "11B",
    "years_of_service": "6",
    "rank_at_separation": "E-4",
}


def pdf(name="dd214.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4", content_type="application/pdf")


class StatusFormTest(TestCase):
    def setUp(self):
        self.user = verified_user()
        self.profile = Profile.objects.create(user=self.user)

    def form(
        self, status=None, services=SERVICES["resume"], veteran=True, doc=True, **extra
    ):
        data = {
            "first_name": "Pat",
            "last_name": "Lee",
            "city": "Portland",
            "state": "OR",
            "phone": "555-0100",
            "linkedin": "https://www.linkedin.com/in/pat",
            **services,
        }
        if status is not None:
            data["status"] = status
        if veteran and status in ("veteran", "both"):
            data.update(VETERAN_DATA)
        data.update(extra)
        files = {"resume": pdf("resume.pdf")}
        if doc:
            files["service_doc"] = pdf()
        # A fresh copy each time: a form mutates the instance it validates
        return ProfileForm(
            data, files=files, instance=Profile.objects.get(pk=self.profile.pk)
        )

    def test_each_status_with_each_service_choice(self):
        for status, (is_veteran, is_fi) in STATUSES.items():
            for name, services in SERVICES.items():
                with self.subTest(status=status, services=name):
                    self.profile = Profile.objects.create(
                        user=verified_user(f"{status}-{name}@example.com")
                    )
                    form = self.form(status=status, services=services)
                    self.assertTrue(form.is_valid(), form.errors)
                    form.save()
                    self.profile.refresh_from_db()
                    self.assertEqual(
                        (
                            self.profile.is_veteran,
                            self.profile.is_formerly_incarcerated,
                        ),
                        (is_veteran, is_fi),
                    )
                    self.assertEqual(
                        self.profile.wants_resume_job_search,
                        "wants_resume_job_search" in services,
                    )
                    self.assertEqual(
                        self.profile.wants_boot_camp, "wants_boot_camp" in services
                    )

    def test_status_is_required(self):
        form = self.form(status=None)
        self.assertFalse(form.is_valid())
        self.assertIn("status", form.errors)

    def test_at_least_one_service_is_required(self):
        for status in STATUSES:
            with self.subTest(status=status):
                form = self.form(status=status, services={})
                self.assertFalse(form.is_valid())
                self.assertIn("wants_resume_job_search", form.errors)

    def test_veteran_needs_dd214_and_details(self):
        for status in ("veteran", "both"):
            with self.subTest(status=status):
                form = self.form(status=status, doc=False)
                self.assertFalse(form.is_valid())
                self.assertIn("service_doc", form.errors)
                form = self.form(status=status, service_branch="")
                self.assertFalse(form.is_valid())
                self.assertIn("service_branch", form.errors)

    def test_formerly_incarcerated_needs_no_document_or_veteran_details(self):
        form = self.form(status="formerly_incarcerated", veteran=False, doc=False)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.service_doc)
        self.assertIsNone(self.profile.service_branch)
        self.assertFalse(self.profile.is_veteran)

    def test_formerly_incarcerated_upload_is_ignored(self):
        form = self.form(status="formerly_incarcerated", veteran=False, doc=True)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.service_doc)

    def test_resume_rule_is_unchanged_for_everyone(self):
        # The resume upload is required today, and stays so for every status (design §3.2)
        for status in STATUSES:
            with self.subTest(status=status):
                form = self.form(status=status)
                form.files.pop("resume", None)
                self.assertFalse(form.is_valid())
                self.assertIn("resume", form.errors)

    def test_signup_page_shows_status_and_services(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("userprofile:onboarding_view"))
        self.assertContains(response, "How do you identify?")
        self.assertContains(response, 'name="wants_resume_job_search"')
        self.assertContains(response, 'name="wants_boot_camp"')
        self.assertNotContains(response, 'name="bootcamp"')


class UpdateProfileFormTest(TestCase):
    def setUp(self):
        self.user = verified_user("fi@example.com")
        self.profile = Profile.objects.create(
            user=self.user,
            is_onboarded=True,
            is_veteran=False,
            is_formerly_incarcerated=True,
        )

    def test_update_has_no_status_and_keeps_it(self):
        form = ProfileForm(
            {
                "first_name": "Pat",
                "last_name": "Lee",
                "city": "Portland",
                "state": "OR",
                "phone": "555-0100",
                "linkedin": "https://www.linkedin.com/in/pat",
                "wants_boot_camp": "on",
            },
            files={"resume": pdf("resume.pdf")},
            instance=self.profile,
        )
        self.assertNotIn("status", form.fields)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.wants_boot_camp)
        self.assertEqual(
            (self.profile.is_veteran, self.profile.is_formerly_incarcerated),
            (False, True),
        )

    def test_formerly_incarcerated_update_page_has_no_dd214_input(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("userprofile:profile_update_view"))
        self.assertNotContains(response, 'name="service_doc"')
        self.assertContains(response, 'name="wants_resume_job_search"')

    def test_veteran_update_page_keeps_dd214_input(self):
        vet = verified_user("vet@example.com")
        Profile.objects.create(user=vet, is_onboarded=True, is_veteran=True)
        self.client.force_login(vet)
        self.assertContains(
            self.client.get(reverse("userprofile:profile_update_view")),
            'name="service_doc"',
        )
