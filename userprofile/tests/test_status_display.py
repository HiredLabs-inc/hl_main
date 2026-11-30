"""IDEA-011 S4: staff badges, the person page services and status, and the people
table (design §3.5, §3.6)."""

from django.test import TestCase
from django.urls import reverse

from pipeline import services
from pipeline.models import Enrollment, Flow
from userprofile.intake import start_intake, verify_and_advance
from userprofile.models import Profile

from .test_onboarding import verified_user
from .test_service_doc import reviewer


def person_with(
    email,
    veteran=False,
    fi=False,
    verified=False,
    fi_verified=False,
    resume=False,
    boot_camp=False,
):
    user = verified_user(email)
    Profile.objects.create(
        user=user,
        is_onboarded=True,
        is_veteran=veteran,
        is_formerly_incarcerated=fi,
        veteran_verified=verified,
        formerly_incarcerated_verified=fi_verified,
        wants_resume_job_search=resume,
        wants_boot_camp=boot_camp,
    )
    return user


class PersonPageTest(TestCase):
    def setUp(self):
        self.client.force_login(reviewer())

    def page(self, user):
        return self.client.get(reverse("staff_person", args=[user.pk]))

    def test_formerly_incarcerated_only_badges(self):
        response = self.page(person_with("fi@example.com", fi=True))
        self.assertContains(response, ">FI<")
        self.assertContains(response, "FI unverified")
        self.assertNotContains(response, "Not a veteran")
        self.assertNotContains(response, "Veteran unverified")

    def test_both_badges_and_verified_states(self):
        response = self.page(
            person_with(
                "both@example.com",
                veteran=True,
                fi=True,
                verified=True,
                fi_verified=True,
            )
        )
        self.assertContains(response, "Vet + FI")
        self.assertContains(response, "Veteran verified")
        self.assertContains(response, "FI verified")

    def test_veteran_only_has_no_status_badge(self):
        response = self.page(person_with("vet@example.com", veteran=True))
        self.assertContains(response, "Veteran unverified")
        self.assertNotContains(response, ">FI<")
        self.assertNotContains(response, "Vet + FI")

    def test_services_asked_for_and_coding_boot_camp_label(self):
        user = person_with("svc@example.com", veteran=True, resume=True, boot_camp=True)
        response = self.page(user)
        self.assertContains(response, "Services asked for")
        self.assertContains(response, "Resume & job search, Coding boot camp")
        self.assertNotContains(response, "Boot camp interest")

    def test_enrolled_in_lists_open_service_flows(self):
        user = person_with("enr@example.com", veteran=True, resume=True)
        services.enroll(user, Flow.objects.get(slug="resume-job-search"), actor=user)
        self.assertContains(self.page(user), "Resume &amp; Job Search")

    def test_formerly_incarcerated_person_is_not_on_the_people_table(self):
        person_with("hidden@example.com", fi=True)
        person_with("vetrow@example.com", veteran=True, fi=True)
        table = self.client.get(reverse("staff_people")).content.decode()
        self.assertNotIn("FI unverified", table)
        self.assertNotIn("Vet + FI", table)
        self.assertNotIn("Formerly incarcerated", table)


class TriageAssignsTest(TestCase):
    def test_triage_assigns_open_service_enrollments(self):
        user = person_with("assign@example.com", veteran=True, resume=True)
        start_intake(user, profile=Profile.objects.get(user=user))
        staff = verified_user("triage-staff@example.com", is_staff=True)
        vet_reviewer = reviewer()
        verify_and_advance(Profile.objects.get(user=user), vet_reviewer, "veteran")
        intake = Enrollment.objects.get(person=user, flow__slug="intake")
        self.assertEqual(intake.current_step.title, "Triage")
        services.complete_triage(intake, [], vet_reviewer, assignee=staff)
        service = Enrollment.objects.get(person=user, flow__slug="resume-job-search")
        self.assertEqual(service.assignee, staff)
        intake.refresh_from_db()
        self.assertEqual(intake.status, Enrollment.Status.COMPLETED)
