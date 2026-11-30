from django.contrib.auth.models import Group
from django.test import TestCase

from pipeline.models import Flow


class IntakeStepOrderTest(TestCase):
    """IDEA-011 §3.3: Intake runs veteran review, then formerly incarcerated
    review, then Triage. Each review step carries the key that routes people to it."""

    def setUp(self):
        self.intake = Flow.objects.get(slug="intake")
        self.steps = list(self.intake.phases.first().steps.order_by("order", "id"))

    def titles(self):
        return [step.title for step in self.steps]

    def test_status_step_sits_between_veteran_review_and_triage(self):
        veteran = self.titles().index("Verify Veteran Status")
        status = self.titles().index("Verify Formerly Incarcerated Status")
        self.assertEqual(status, veteran + 1)
        self.assertEqual(self.titles()[status + 1], "Triage")

    def test_keys_and_permissions(self):
        by_title = {step.title: step for step in self.steps}
        self.assertEqual(by_title["Verify Veteran Status"].applies_to, "veteran")
        self.assertEqual(
            by_title["Verify Veteran Status"].required_permission,
            "userprofile.review_veteran_status",
        )
        status = by_title["Verify Formerly Incarcerated Status"]
        self.assertEqual(status.applies_to, "formerly_incarcerated")
        self.assertEqual(
            status.required_permission,
            "userprofile.review_formerly_incarcerated_status",
        )
        self.assertFalse(by_title["Triage"].applies_to)
        self.assertEqual(by_title["Triage"].required_permission, "")

    def test_veteran_reviewers_can_verify_formerly_incarcerated_status(self):
        group = Group.objects.get(name="Veteran reviewers")
        self.assertTrue(
            group.permissions.filter(
                codename="review_formerly_incarcerated_status",
                content_type__app_label="userprofile",
            ).exists()
        )
