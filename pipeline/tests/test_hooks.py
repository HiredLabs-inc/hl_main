from django.core import serializers
from django.test import TestCase

from pipeline import services
from pipeline.models import Flow, Step
from pipeline.tests.test_dashboard import person


class AfterChangeHooksTest(TestCase):
    """AFTER_CHANGE_HOOKS run once a change commits (IDEA-012 §3.6)"""

    def setUp(self):
        self.calls = []
        self.hook = lambda enrollment, change: self.calls.append(
            (enrollment.pk, change)
        )
        services.AFTER_CHANGE_HOOKS.append(self.hook)
        self.addCleanup(services.AFTER_CHANGE_HOOKS.remove, self.hook)
        self.flow = Flow.objects.get(slug="boot-camp")
        self.steps = list(Step.objects.filter(phase__flow=self.flow))

    def test_each_change_runs_the_hooks_on_commit(self):
        with self.captureOnCommitCallbacks(execute=True):
            enrollment = services.enroll(person("a@example.com"), self.flow, None)
            self.assertEqual(self.calls, [])  # not before the commit
        with self.captureOnCommitCallbacks(execute=True):
            services.move_to_step(enrollment, self.steps[1], None)
        with self.captureOnCommitCallbacks(execute=True):
            services.set_status(enrollment, "withdrawn", None)
        with self.captureOnCommitCallbacks(execute=True):
            services.reopen(enrollment, None)
        self.assertEqual(
            self.calls,
            [
                (enrollment.pk, "enrolled"),
                (enrollment.pk, "step"),
                (enrollment.pk, "status"),
                (enrollment.pk, "reopened"),
            ],
        )

    def test_no_change_runs_nothing(self):
        enrollment = services.enroll(person("a@example.com"), self.flow, None)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            services.move_to_step(enrollment, enrollment.current_step, None)
            services.set_status(enrollment, "active", None)
            services.reopen(enrollment, None)
        self.assertEqual(callbacks, [])

    def test_a_failing_hook_doesnt_stop_the_others(self):
        def broken(enrollment, change):
            raise RuntimeError("boom")

        services.AFTER_CHANGE_HOOKS.insert(0, broken)
        self.addCleanup(services.AFTER_CHANGE_HOOKS.remove, broken)
        with (
            self.assertLogs("pipeline.services", "ERROR"),
            self.captureOnCommitCallbacks(execute=True),
        ):
            enrollment = services.enroll(person("a@example.com"), self.flow, None)
        self.assertEqual(self.calls, [(enrollment.pk, "enrolled")])


class NaturalKeyTest(TestCase):
    """Fixtures refer to flows and steps by name (IDEA-012 §3.10)"""

    def test_round_trip(self):
        step = Step.objects.get(phase__flow__slug="boot-camp", title="Confirmed")
        self.assertEqual(step.natural_key(), ("boot-camp", "Confirmed"))
        self.assertEqual(
            Step.objects.get_by_natural_key("boot-camp", "Confirmed"), step
        )
        self.assertEqual(Flow.objects.get_by_natural_key("boot-camp"), step.flow)
        self.assertEqual(
            list(Flow.objects.for_people().values_list("slug", flat=True))[2],
            "boot-camp",
        )

    def test_enrollment_serializes_with_names(self):
        enrollment = services.enroll(
            person("a@example.com"), Flow.objects.get(slug="boot-camp"), None
        )
        data = serializers.serialize(
            "python", [enrollment], use_natural_foreign_keys=True
        )[0]["fields"]
        self.assertEqual(data["flow"], ("boot-camp",))
        self.assertEqual(data["current_step"], ("boot-camp", "Send Commitment Form"))
