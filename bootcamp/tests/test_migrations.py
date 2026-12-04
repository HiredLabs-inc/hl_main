import importlib
from datetime import date, datetime, timezone
from unittest import mock

from django.apps import apps as global_apps
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from pipeline.tests.old_pipeline import seed_fresh_flows

confirmed_step = importlib.import_module("bootcamp.migrations.0003_confirmed_step")

BEFORE_MOVE = [("userprofile", "0027_remove_profile_bootcamp")]
BEFORE_STEPS = [("bootcamp", "0002_session_details_and_automation")]
AFTER_STEPS = [("bootcamp", "0003_confirmed_step")]
ENTERED = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)  # noqa: UP017 (3.10 image)


class MigrationTestCase(TransactionTestCase):
    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def migrate(self, target):
        executor = MigrationExecutor(connection)
        executor.migrate(target)
        return executor.loader.project_state(target).apps


class ModelMoveTest(MigrationTestCase):
    """IDEA-012 §3.1: the move to bootcamp is state only"""

    def test_tables_and_data_stay(self):
        old = self.migrate(BEFORE_MOVE)
        Session = old.get_model("userprofile", "BootCampSession")
        session = Session.objects.create(start_date=date(2027, 1, 12))
        self.assertEqual(Session._meta.db_table, "userprofile_bootcampsession")

        self.migrate(AFTER_STEPS)
        Session = global_apps.get_model("bootcamp", "BootCampSession")
        moved = Session.objects.get(pk=session.pk)
        self.assertEqual(moved.start_date, date(2027, 1, 12))
        self.assertEqual(moved.class_days, "TU,TH")
        self.assertFalse(moved.applicant_emails_enabled)

    def test_content_types_follow(self):
        self.migrate(BEFORE_MOVE)
        ContentType = global_apps.get_model("contenttypes", "ContentType")
        ContentType.objects.filter(app_label="bootcamp").delete()
        ContentType.objects.get_or_create(
            app_label="userprofile", model="bootcampsession"
        )
        self.migrate(AFTER_STEPS)
        self.assertTrue(
            ContentType.objects.filter(
                app_label="bootcamp", model="bootcampsession"
            ).exists()
        )
        self.assertFalse(
            ContentType.objects.filter(
                app_label="userprofile", model="bootcampsession"
            ).exists()
        )


class ConfirmedStepTest(MigrationTestCase):
    """IDEA-012 §3.9. Reversing 0003 puts back prod's steps, so these tests
    start from prod's shape."""

    def setUp(self):
        # Earlier TransactionTestCases flush the flows the migrations seeded
        if not global_apps.get_model("pipeline", "Flow").objects.exists():
            seed_fresh_flows()
            confirmed_step.forwards(global_apps, None)
        self.old = self.migrate(BEFORE_STEPS)
        Step = self.old.get_model("pipeline", "Step")
        self.steps = {
            step.title: step
            for step in Step.objects.filter(phase__flow__slug="boot-camp")
        }
        self.User = self.old.get_model("auth", "User")
        self.Enrollment = self.old.get_model("pipeline", "Enrollment")
        self.Seat = self.old.get_model("bootcamp", "BootCampSeat")
        self.Session = self.old.get_model("bootcamp", "BootCampSession")

    def enroll(self, name, step, session=None):
        user = self.User.objects.create(username=name, email=f"{name}@example.com")
        enrollment = self.Enrollment.objects.create(
            person=user,
            flow=self.steps[step].phase.flow,
            current_step=self.steps[step],
            step_entered_at=ENTERED,
        )
        if session is not None:
            self.Seat.objects.create(enrollment=enrollment, session=session)
        return enrollment.pk

    def test_starts_from_prods_steps(self):
        for title in (
            "Send Waitlist 1 Message",
            "Send Waitlist 2 Message",
            "Send Enrollment Confirmation",
            "Send Calendar Invite",
            "Send pre-course survey",
            "Send Instructor Intro",
        ):
            self.assertIn(title, self.steps)
        self.assertNotIn("Confirmed", self.steps)

    def test_people_move_and_keep_their_step_date(self):
        session = self.Session.objects.create(start_date=date(2027, 1, 12))
        people = {
            "confirmation": self.enroll("a", "Send Enrollment Confirmation", session),
            "invite": self.enroll("b", "Send Calendar Invite", session),
            "survey": self.enroll("c", "Send pre-course survey"),
            "intro": self.enroll("d", "Send Instructor Intro", session),
            "waitlist": self.enroll("e", "Send Waitlist 2 Message"),
            "untouched": self.enroll("f", "Fill out Commitment Form", session),
        }
        self.migrate(AFTER_STEPS)
        Enrollment = global_apps.get_model("pipeline", "Enrollment")
        Message = global_apps.get_model("bootcamp", "Message")
        Activity = global_apps.get_model("pipeline", "Activity")
        Step = global_apps.get_model("pipeline", "Step")

        def step_of(key):
            return Enrollment.objects.get(pk=people[key]).current_step.title

        for key in ("confirmation", "invite", "survey", "intro"):
            self.assertEqual(step_of(key), "Confirmed")
        self.assertEqual(step_of("waitlist"), "Priority Enrollment - Next Cycle")
        self.assertEqual(step_of("untouched"), "Fill out Commitment Form")
        self.assertTrue(
            all(e.step_entered_at == ENTERED for e in Enrollment.objects.all())
        )
        change = Activity.objects.get(enrollment_id=people["intro"], kind="step_change")
        self.assertEqual(
            (change.text, change.from_value, change.to_value, change.actor),
            (
                "Boot camp automation (IDEA-012)",
                "Send Instructor Intro",
                "Confirmed",
                None,
            ),
        )

        def sent(key):
            return sorted(
                Message.objects.filter(enrollment_id=people[key]).values_list(
                    "touchpoint", flat=True
                )
            )

        self.assertEqual(sent("confirmation"), ["commitment_request"])
        self.assertEqual(sent("invite"), ["commitment_request", "confirmation"])
        self.assertEqual(sent("survey"), ["commitment_request", "confirmation"])
        self.assertEqual(
            sent("intro"), ["commitment_request", "confirmation", "pre_course_survey"]
        )
        self.assertEqual(sent("waitlist"), [])
        message = Message.objects.filter(enrollment_id=people["intro"]).first()
        self.assertEqual(
            (message.subject, message.session_id, message.sent_at, message.sent_by),
            ("Sent before automation", session.pk, ENTERED, None),
        )
        self.assertIsNone(
            Message.objects.filter(enrollment_id=people["survey"]).first().session_id
        )
        self.assertEqual(
            list(
                Step.objects.filter(phase__flow__slug="boot-camp").values_list(
                    "title", flat=True
                )
            ),
            [
                "Send Commitment Form",
                "Fill out Commitment Form",
                "Confirmed",
                "Active Student",
                "Priority Enrollment - Next Cycle",
                "Never Committed",
                "Make Way for Enlisted",
                "Graduated",
            ],
        )

    def test_ended_enrollments_move_too(self):
        pk = self.enroll("ended", "Send Calendar Invite")
        self.Enrollment.objects.filter(pk=pk).update(
            status="withdrawn", ended_at=ENTERED
        )
        self.migrate(AFTER_STEPS)
        Enrollment = global_apps.get_model("pipeline", "Enrollment")
        self.assertEqual(Enrollment.objects.get(pk=pk).current_step.title, "Confirmed")

    def test_stops_if_someone_is_left_on_a_removed_step(self):
        self.enroll("stuck", "Send Calendar Invite")
        # Simulate someone the move missed by making the move a no-op
        with (
            mock.patch.object(confirmed_step, "_move"),
            self.assertRaisesMessage(RuntimeError, "Send Calendar Invite"),
        ):
            self.migrate(AFTER_STEPS)
