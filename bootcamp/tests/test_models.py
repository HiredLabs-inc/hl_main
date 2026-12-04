from datetime import date, time

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from bootcamp.forms import SessionForm
from bootcamp.models import (
    FLYER_MAX_BYTES,
    BootCampSession,
    parse_class_days,
    validate_flyer,
)


class ScheduleTextTest(TestCase):
    def test_default_schedule(self):
        session = BootCampSession(start_date=date(2027, 1, 12))
        self.assertEqual(
            session.schedule_text, "Tuesdays and Thursdays, 6:00–7:30 pm Pacific"
        )

    def test_three_days_and_times_across_noon(self):
        session = BootCampSession(
            start_date=date(2027, 1, 12),
            class_days="mo, we,FR",
            class_start_time=time(11, 30),
            class_end_time=time(13, 0),
        )
        self.assertEqual(
            session.schedule_text,
            "Mondays, Wednesdays, and Fridays, 11:30 am–1:00 pm Pacific",
        )

    def test_class_days(self):
        self.assertEqual(parse_class_days("TU,TH"), ["TU", "TH"])
        for bad in ("", "Tuesday", "TU,XX"):
            with self.subTest(days=bad), self.assertRaises(ValidationError):
                parse_class_days(bad)


class SessionRulesTest(TestCase):
    def session(self, **fields):
        return BootCampSession(start_date=date(2027, 1, 12), **fields)

    def errors(self, session):
        try:
            session.clean()
        except ValidationError as error:
            return error.message_dict
        return {}

    def test_old_sessions_still_save(self):
        BootCampSession.objects.create(start_date=date(2027, 1, 12)).full_clean()

    def test_applicant_emails_need_end_date_and_zoom_link(self):
        errors = self.errors(self.session(applicant_emails_enabled=True))
        self.assertEqual(
            errors["applicant_emails_enabled"], ["Set the end date, Zoom link first."]
        )
        ready = self.session(
            applicant_emails_enabled=True,
            end_date=date(2027, 2, 18),
            meeting_url="https://zoom.us/j/1",
        )
        self.assertEqual(self.errors(ready), {})

    def test_partner_outreach_needs_the_flyer(self):
        errors = self.errors(self.session(partner_outreach_enabled=True))
        self.assertEqual(
            errors["partner_outreach_enabled"], ["Upload the flyer first."]
        )
        self.assertEqual(
            self.errors(self.session(partner_outreach_enabled=True, flyer="f.pdf")), {}
        )

    def test_dates_and_times_in_order(self):
        errors = self.errors(
            self.session(
                end_date=date(2027, 1, 1),
                class_start_time=time(19),
                class_end_time=time(18),
                class_days="Tues",
            )
        )
        self.assertEqual(set(errors), {"end_date", "class_end_time", "class_days"})

    def test_flyer_must_be_a_small_pdf(self):
        validate_flyer(SimpleUploadedFile("flyer.PDF", b"%PDF-1.4"))
        with self.assertRaisesMessage(ValidationError, "must be a PDF"):
            validate_flyer(SimpleUploadedFile("flyer.png", b"png"))
        big = SimpleUploadedFile("flyer.pdf", b"x" * (FLYER_MAX_BYTES + 1))
        with self.assertRaisesMessage(ValidationError, "5 MB"):
            validate_flyer(big)


class SessionFormTest(TestCase):
    def data(self, **overrides):
        return {
            "start_date": "2027-01-12",
            "end_date": "",
            "class_days": "TU,TH",
            "class_start_time": "18:00",
            "class_end_time": "19:30",
            "meeting_url": "",
            "location_note": "",
            "instructor": "",
            **overrides,
        }

    def test_blank_end_date_is_six_weeks_on(self):
        form = SessionForm(self.data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().end_date, date(2027, 2, 18))

    def test_switch_says_whats_missing(self):
        form = SessionForm(self.data(applicant_emails_enabled="on"))
        self.assertFalse(form.is_valid())
        self.assertEqual(
            form.errors["applicant_emails_enabled"], ["Set the Zoom link first."]
        )

    def test_instructors_are_active_staff(self):
        staff = User.objects.create_user("teach@example.com", is_staff=True)
        User.objects.create_user("student@example.com")
        self.assertEqual(list(SessionForm().fields["instructor"].queryset), [staff])
