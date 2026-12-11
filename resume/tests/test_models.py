from datetime import date

from django.test import TestCase

from cold_apply.models import Participant
from cold_apply.tests.factories import UserFactory
from resume.models import (
    Bullet,
    CertProjectActivity,
    Concentration,
    Degree,
    Education,
    Experience,
    Organization,
    Overview,
    Position,
)


class ResumeModelStrTest(TestCase):
    """How resume records name themselves in admin and forms."""

    @classmethod
    def setUpTestData(cls):
        cls.participant = Participant.objects.create(user=UserFactory())
        cls.org = Organization.objects.create(
            name="Acme Corporation", website="https://www.acme.com"
        )
        cls.position = Position.objects.create(title="Software Engineer")

    def test_overview_is_its_title(self):
        overview = Overview.objects.create(
            text="Job overview text", title=self.position, participant=self.participant
        )
        self.assertEqual(str(overview), "Software Engineer")

    def test_organization_and_position(self):
        self.assertEqual(str(self.org), "Acme Corporation")
        self.assertEqual(str(self.position), "Software Engineer")

    def test_degree_and_concentration(self):
        degree = Degree.objects.create(name="Bachelor of Science", abbr="BSc")
        concentration = Concentration.objects.create(name="Computer Science")
        self.assertEqual(str(degree), "BSc: Bachelor of Science")
        self.assertEqual(str(concentration), "Computer Science")

    def test_experience_shows_present_without_an_end_date(self):
        experience = Experience.objects.create(
            org=self.org,
            position=self.position,
            start_date=date(2022, 1, 1),
            participant=self.participant,
        )
        self.assertEqual(
            str(experience),
            "Acme Corporation: Software Engineer - 2022-01-01 - Present",
        )

    def test_bullet(self):
        experience = Experience.objects.create(
            org=self.org,
            position=self.position,
            start_date=date(2022, 1, 1),
            end_date=date(2023, 1, 1),
            participant=self.participant,
        )
        bullet = Bullet.objects.create(
            experience=experience, text="Test bullet", type="Work"
        )
        self.assertEqual(
            str(bullet),
            f"{bullet.id}: Test bullet, Acme Corporation: Software Engineer"
            " - 2022-01-01 - 2023-01-01",
        )

    def test_education_marks_in_progress(self):
        education = Education.objects.create(
            org=self.org,
            degree=Degree.objects.create(name="Science", abbr="BSc"),
            concentration=Concentration.objects.create(name="Physics"),
            participant=self.participant,
            status=Education.EducationStatus.IN_PROGRESS,
        )
        self.assertEqual(
            str(education), "Acme Corporation: BSc: Science in Physics (in progress)"
        )

    def test_cert_project_activity(self):
        cert = CertProjectActivity.objects.create(
            org=self.org,
            title="Test Title",
            description="Test Description",
            variety="Certification",
            participant=self.participant,
        )
        self.assertEqual(str(cert), "Acme Corporation: Test Title")
