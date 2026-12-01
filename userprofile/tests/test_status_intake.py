"""IDEA-011 S3: status verification in Intake, auto-enrollment in services, and
adding a service after signup (design §3.3, §3.4, §3.5)."""

from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from pipeline import services
from pipeline.models import Enrollment, Flow
from userprofile.intake import start_intake, verify_and_advance
from userprofile.models import Profile

from .test_onboarding import verified_user
from .test_service_doc import reviewer


def applicant(email, status, resume=False, boot_camp=False):
    user = verified_user(email)
    profile = Profile.objects.create(
        user=user,
        is_onboarded=True,
        is_veteran=status in ("veteran", "both"),
        is_formerly_incarcerated=status in ("formerly_incarcerated", "both"),
        wants_resume_job_search=resume,
        wants_boot_camp=boot_camp,
    )
    start_intake(user, profile=profile)
    return user, profile


def status_reviewer(email="fi-reviewer@example.com"):
    user = verified_user(email, is_staff=True)
    user.user_permissions.add(
        Permission.objects.get(codename="review_formerly_incarcerated_status")
    )
    return user


def intake_step(user):
    return Enrollment.objects.get(person=user, flow__slug="intake").current_step.title


def service_flows(user):
    return sorted(
        Enrollment.objects.filter(person=user, ended_at__isnull=True)
        .exclude(flow__slug="intake")
        .values_list("flow__slug", flat=True)
    )


class RoutingTest(TestCase):
    def test_veteran_only_goes_veteran_then_triage(self):
        user, profile = applicant("vet@example.com", "veteran")
        self.assertEqual(intake_step(user), "Verify Veteran Status")
        verify_and_advance(profile, reviewer(), "veteran")
        self.assertEqual(intake_step(user), "Triage")

    def test_formerly_incarcerated_only_skips_veteran_review(self):
        user, profile = applicant("fi@example.com", "formerly_incarcerated")
        self.assertEqual(intake_step(user), "Verify Formerly Incarcerated Status")
        verify_and_advance(profile, status_reviewer(), "formerly_incarcerated")
        self.assertEqual(intake_step(user), "Triage")
        profile.refresh_from_db()
        self.assertTrue(profile.formerly_incarcerated_verified)
        self.assertFalse(profile.veteran_verified)

    def test_both_goes_through_both_in_order(self):
        user, profile = applicant("both@example.com", "both")
        self.assertEqual(intake_step(user), "Verify Veteran Status")
        verify_and_advance(profile, reviewer(), "veteran")
        self.assertEqual(intake_step(user), "Verify Formerly Incarcerated Status")
        verify_and_advance(profile, status_reviewer(), "formerly_incarcerated")
        self.assertEqual(intake_step(user), "Triage")

    def test_verifying_the_wrong_kind_changes_nothing(self):
        user, profile = applicant("both2@example.com", "both")
        self.assertIsNone(
            verify_and_advance(profile, status_reviewer(), "formerly_incarcerated")
        )
        self.assertEqual(intake_step(user), "Verify Veteran Status")
        profile.refresh_from_db()
        self.assertFalse(profile.formerly_incarcerated_verified)


class AutoEnrollTest(TestCase):
    def test_services_enroll_when_last_verification_passes(self):
        user, profile = applicant(
            "auto@example.com", "formerly_incarcerated", resume=True, boot_camp=True
        )
        self.assertEqual(service_flows(user), [])
        verify_and_advance(profile, status_reviewer(), "formerly_incarcerated")
        self.assertEqual(service_flows(user), ["boot-camp", "resume-job-search"])

    def test_auto_enroll_happens_once(self):
        user, profile = applicant("once@example.com", "veteran", resume=True)
        verify_and_advance(profile, reviewer(), "veteran")
        self.assertEqual(service_flows(user), ["resume-job-search"])
        self.assertEqual(
            Enrollment.objects.filter(
                person=user, flow__slug="resume-job-search"
            ).count(),
            1,
        )

    def test_no_services_means_no_service_enrollments(self):
        user, profile = applicant("none@example.com", "veteran", resume=True)
        Profile.objects.filter(user=user).update(wants_resume_job_search=False)
        profile.refresh_from_db()
        verify_and_advance(profile, reviewer(), "veteran")
        self.assertEqual(service_flows(user), [])


class StatusReviewPermissionTest(TestCase):
    def setUp(self):
        self.user, self.profile = applicant(
            "fi-view@example.com", "formerly_incarcerated"
        )
        self.url = reverse(
            "userprofile:formerly_incarcerated_verify_view", args=[self.user.pk]
        )

    def test_veteran_reviewer_without_status_permission_is_refused(self):
        veteran_only = verified_user("vet-only@example.com", is_staff=True)
        veteran_only.user_permissions.add(
            Permission.objects.get(codename="review_veteran_status")
        )
        self.client.force_login(veteran_only)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertEqual(intake_step(self.user), "Verify Formerly Incarcerated Status")

    def test_status_reviewer_verifies_and_is_redirected_to_person(self):
        self.client.force_login(status_reviewer())
        response = self.client.post(self.url)
        self.assertRedirects(
            response,
            reverse("staff_person", args=[self.user.pk]),
            fetch_redirect_response=False,
        )
        self.assertEqual(intake_step(self.user), "Triage")

    def test_get_is_not_allowed(self):
        self.client.force_login(status_reviewer())
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_press_when_not_waiting_changes_nothing(self):
        self.client.force_login(status_reviewer())
        self.client.post(self.url)
        response = self.client.post(self.url, follow=True)
        self.assertContains(
            response, "aren&#x27;t waiting for formerly incarcerated status review"
        )
        self.assertEqual(intake_step(self.user), "Triage")

    def test_person_page_shows_button_only_to_status_reviewers(self):
        person_url = reverse("staff_person", args=[self.user.pk])
        self.client.force_login(status_reviewer())
        self.assertContains(self.client.get(person_url), "Verified, move to Triage")
        veteran_only = verified_user("vet-view@example.com", is_staff=True)
        veteran_only.user_permissions.add(
            Permission.objects.get(codename="review_veteran_status")
        )
        self.client.force_login(veteran_only)  # no status permission
        self.assertNotContains(self.client.get(person_url), "Verified, move to")


class AddServiceAfterSignupTest(TestCase):
    def setUp(self):
        self.url = reverse("userprofile:profile_update_view")

    def post_services(self, user, **services):
        self.client.force_login(user)
        data = {
            "first_name": "Pat",
            "last_name": "Lee",
            "city": "Portland",
            "state": "OR",
            "phone": "555-0100",
            "linkedin": "https://www.linkedin.com/in/pat",
            "resume": self.resume(),
            **{k: "on" for k, v in services.items() if v},
        }
        return self.client.post(self.url, data)

    def resume(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        return SimpleUploadedFile(
            "resume.pdf", b"%PDF-1.4", content_type="application/pdf"
        )

    def test_adding_a_service_after_verification_enrolls(self):
        user, profile = applicant("later@example.com", "veteran")
        verify_and_advance(profile, reviewer(), "veteran")
        self.post_services(user, wants_boot_camp=True)
        self.assertEqual(service_flows(user), ["boot-camp"])

    def test_adding_a_service_during_verification_waits_for_auto_enroll(self):
        user, profile = applicant("waiting@example.com", "veteran")
        self.post_services(user, wants_boot_camp=True)
        self.assertEqual(service_flows(user), [])
        profile.refresh_from_db()
        verify_and_advance(profile, reviewer(), "veteran")
        self.assertEqual(service_flows(user), ["boot-camp"])

    def test_removing_a_service_ends_nothing(self):
        user, profile = applicant("remove@example.com", "veteran", resume=True)
        verify_and_advance(profile, reviewer(), "veteran")
        self.post_services(user)  # no services ticked
        profile.refresh_from_db()
        self.assertFalse(profile.wants_resume_job_search)
        self.assertEqual(service_flows(user), ["resume-job-search"])

    def test_status_cannot_be_changed_on_update(self):
        user, profile = applicant("fi-stays@example.com", "formerly_incarcerated")
        self.post_services(user, wants_boot_camp=True)
        profile.refresh_from_db()
        self.assertEqual(
            (profile.is_veteran, profile.is_formerly_incarcerated), (False, True)
        )
