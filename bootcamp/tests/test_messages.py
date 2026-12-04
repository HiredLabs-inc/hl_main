from collections import Counter
from datetime import date

from django.apps import apps
from django.contrib.auth import authenticate
from django.core.management import call_command
from django.core.management.color import no_style
from django.db import IntegrityError, connection, transaction
from django.test import TestCase

from bootcamp import services as bootcamp
from bootcamp.models import BootCampSeat, BootCampSession, FormRequest, Message
from hlagents.models import Lead
from pipeline import services
from pipeline.models import Enrollment, Flow
from pipeline.tests.test_dashboard import person


class MessageOnceTest(TestCase):
    """A Message row claims a touchpoint, so each is sent once (design §3.6)"""

    @classmethod
    def setUpTestData(cls):
        cls.enrollment = services.enroll(
            person("vet@example.com"), Flow.objects.get(slug="boot-camp"), None
        )
        cls.session = BootCampSession.objects.create(start_date=date(2027, 1, 12))

    def claim(self, touchpoint, session=None, key_suffix=0):
        return Message.objects.create(
            enrollment=self.enrollment,
            touchpoint=touchpoint,
            session=session,
            key_suffix=key_suffix,
        )

    def test_once_per_enrollment_touchpoint_and_session(self):
        self.claim("confirmation", self.session)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.claim("confirmation", self.session)
        other = BootCampSession.objects.create(start_date=date(2027, 3, 30))
        self.claim("confirmation", other)
        self.claim("confirmation", self.session, key_suffix=1)

    def test_once_without_a_session(self):
        self.claim("waitlist_welcome")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.claim("waitlist_welcome")
        self.claim("waitlist_checkin", key_suffix=1)
        self.claim("waitlist_checkin", key_suffix=2)


class FixtureTest(TestCase):
    """bootcamp_test_data loads on a fresh database, twice (design §3.10)"""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        # loaddata moves the id sequences past 900000, and rolling back doesn't
        # undo that. Put them back so later tests get the ids they expect.
        models = [
            apps.get_model(label)
            for label in (
                "auth.User",
                "account.EmailAddress",
                "userprofile.Profile",
                "pipeline.Enrollment",
                "bootcamp.BootCampSession",
                "bootcamp.BootCampSeat",
                "bootcamp.FormRequest",
                "bootcamp.FormResponse",
                "hlagents.Lead",
            )
        ]
        with connection.cursor() as cursor:
            for sql in connection.ops.sequence_reset_sql(no_style(), models):
                cursor.execute(sql)

    def load(self):
        call_command("loaddata", "bootcamp_test_data", verbosity=0)

    def test_loads_twice_with_the_step_spread(self):
        self.load()
        self.load()
        applicants = Enrollment.objects.filter(
            flow__slug="boot-camp", person__email__startswith="info+bc-test-"
        )
        self.assertEqual(
            Counter(e.current_step.title for e in applicants),
            {
                "Send Commitment Form": 5,
                "Fill out Commitment Form": 2,
                "Confirmed": 2,
                "Priority Enrollment - Next Cycle": 1,
                "Active Student": 1,
                "Never Committed": 1,
            },
        )
        seated = BootCampSeat.objects.filter(enrollment__in=applicants)
        self.assertEqual(seated.count(), 6)
        session = BootCampSession.objects.get(pk=900001)
        self.assertFalse(
            session.applicant_emails_enabled or session.partner_outreach_enabled
        )
        self.assertEqual(session.applicant_emails_missing(), [])
        self.assertTrue(all(e.person.profile.wants_boot_camp for e in applicants))
        self.assertTrue(
            all(e.person.emailaddress_set.get().verified for e in applicants)
        )

    def test_form_requests_and_responses(self):
        self.load()
        self.load()
        requests = FormRequest.objects.filter(pk__gte=900001)
        self.assertEqual(
            Counter(
                (r.enrollment.current_step.title, r.kind, r.is_submitted)
                for r in requests
            ),
            {
                ("Fill out Commitment Form", "commitment", False): 2,
                ("Confirmed", "commitment", True): 2,
                ("Confirmed", "pre_course", False): 1,
            },
        )
        self.assertEqual(
            sorted(
                r.response.flagged for r in requests.filter(submitted_at__isnull=False)
            ),
            [False, True],
        )
        confirmed = requests.filter(kind="commitment", submitted_at__isnull=False)
        self.assertTrue(
            all(bootcamp.has_committed(r.enrollment, r.session) for r in confirmed)
        )

    def test_partners_cover_the_recipient_rules(self):
        self.load()
        partners = Lead.objects.filter(pk__gte=900001, kind="outreach")
        self.assertEqual(partners.count(), 5)
        self.assertEqual(partners.filter(opted_out_at__isnull=False).count(), 1)
        self.assertEqual(partners.filter(bounces__gte=3).count(), 1)
        self.assertEqual(
            set(
                Enrollment.objects.filter(lead__in=partners).values_list(
                    "current_step__title", flat=True
                )
            ),
            {"Partner"},
        )

    def test_shared_password_and_no_staff(self):
        self.load()
        user = authenticate(
            username="info+bc-test-01@hiredlabs.org", password="bootcamp-test"
        )
        self.assertIsNotNone(user)
        self.assertFalse(user.is_staff or user.is_superuser)
