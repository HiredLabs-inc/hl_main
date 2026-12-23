import re
from datetime import date, timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail, signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from bootcamp import applicant_forms
from bootcamp import services as bootcamp
from bootcamp.forms import OTHER
from bootcamp.models import (
    BootCampSession,
    EmailTemplate,
    FormRequest,
    FormResponse,
    FormTemplate,
    Question,
)
from pipeline import services
from pipeline.models import Activity, Flow, Step
from pipeline.tests.test_actions import events
from pipeline.tests.test_dashboard import person

from .test_schedule import at
from .test_staff_pages import give_manage_sessions

Kind = FormTemplate.Kind


class FormTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user("staff@example.com", is_staff=True)
        cls.flow = Flow.objects.get(slug="boot-camp")
        cls.steps = {
            step.title: step for step in Step.objects.filter(phase__flow=cls.flow)
        }
        cls.session = BootCampSession.objects.create(
            start_date=date(2027, 1, 12),
            end_date=date(2027, 2, 18),
            meeting_url="https://zoom.us/j/1",
        )
        cls.later = BootCampSession.objects.create(start_date=date(2027, 4, 6))
        cls.commitment = FormTemplate.objects.get(kind=Kind.COMMITMENT, active=True)
        cls.questions = list(cls.commitment.questions.all())

    def setUp(self):
        self.person = person("pat@example.com", "Pat", "Vet")
        self.enrollment = services.enroll(self.person, self.flow, None)
        bootcamp.assign_session(self.enrollment, self.session, self.staff)
        self.enrollment.refresh_from_db()
        self.form_request = applicant_forms.request_form(
            self.enrollment, Kind.COMMITMENT
        )

    def url(self, form_request=None):
        return reverse(
            "bootcamp:form",
            args=[applicant_forms.make_token(form_request or self.form_request)],
        )

    def answers(self, first="Yes", **extra):
        q1, q2, q3, q4 = self.questions
        return {
            f"q{q1.pk}": first,
            f"q{q2.pk}": "Yes",
            f"q{q3.pk}": "Maybe",
            f"q{q4.pk}": "To get a developer job.",
            **extra,
        }


class SeededFormsTest(FormTestCase):
    def test_the_three_forms_from_the_reference(self):
        forms = {
            template.kind: template
            for template in FormTemplate.objects.filter(active=True)
        }
        self.assertEqual(set(forms), set(Kind.values))
        commitment = [(q.kind, q.required, q.expected) for q in self.questions]
        self.assertEqual(
            commitment,
            [
                ("choice", True, "Yes"),
                ("choice", True, "Yes"),
                ("choice", True, ""),
                ("paragraph", True, ""),
            ],
        )
        self.assertIn("{start_date}", self.questions[0].text)
        pre = forms[Kind.PRE_COURSE].questions.all()
        self.assertEqual([q.required for q in pre], [False] * 6)
        post = list(forms[Kind.POST_COURSE].questions.all())
        self.assertEqual(len(post), 8)
        self.assertEqual(
            (post[0].kind, post[0].scale_min, post[0].scale_max), ("scale", 1, 10)
        )
        self.assertEqual([q.required for q in post], [True] * 7 + [False])
        for template in forms.values():
            template.full_clean()
            for question in template.questions.all():
                question.full_clean()


class ModelRulesTest(FormTestCase):
    def test_one_active_form_per_kind(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FormTemplate.objects.create(kind=Kind.COMMITMENT, title="Another")
        FormTemplate.objects.create(kind=Kind.COMMITMENT, title="Draft", active=False)

    def test_question_checks(self):
        cases = [
            ({"kind": "choice", "choices": ""}, "choices"),
            ({"kind": "choice", "choices": "Yes\nNo", "expected": "Maybe"}, "expected"),
            ({"kind": "paragraph", "expected": "Yes"}, "expected"),
            ({"kind": "scale", "scale_min": 5, "scale_max": 5}, "scale_max"),
            ({"kind": "short", "text": "Hi {first_nmae}"}, "text"),
        ]
        for fields, error in cases:
            with self.subTest(fields=fields):
                question = Question(template=self.commitment, **{"text": "Q", **fields})
                with self.assertRaises(ValidationError) as caught:
                    question.full_clean()
                self.assertIn(error, caught.exception.message_dict)

    def test_template_placeholders_are_checked(self):
        self.commitment.intro = "Starts {start_dat}"
        with self.assertRaises(ValidationError) as caught:
            self.commitment.full_clean()
        self.assertIn("Unknown placeholder {start_dat}", str(caught.exception))

    def test_one_request_per_kind_and_session(self):
        again = applicant_forms.request_form(self.enrollment, Kind.COMMITMENT)
        self.assertEqual(again, self.form_request)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FormRequest.objects.create(
                enrollment=self.enrollment,
                session=self.session,
                template=self.commitment,
            )
        other = applicant_forms.request_form(
            self.enrollment, Kind.COMMITMENT, self.later
        )
        self.assertNotEqual(other, self.form_request)

    def test_request_needs_a_session_and_a_boot_camp_enrollment(self):
        waiting = services.enroll(person("wait@example.com"), self.flow, None)
        with self.assertRaisesMessage(ValidationError, "Give them a session first."):
            applicant_forms.request_form(waiting, Kind.COMMITMENT)
        job_search = services.enroll(
            self.person, Flow.objects.get(slug="resume-job-search"), None
        )
        with self.assertRaises(ValidationError):
            applicant_forms.request_form(job_search, Kind.COMMITMENT)


class TokenTest(FormTestCase):
    def test_good_token_opens_its_form_without_login(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Coding boot camp commitment form")
        # Placeholders in the questions are filled from the session
        self.assertContains(response, "Tuesday, January 12, 2027")
        self.assertContains(response, "Tuesdays and Thursdays, 6:00–7:30 pm Pacific")
        self.assertContains(response, "Thursday, February 18, 2027")
        self.assertNotContains(response, "{start_date}")

    def test_bad_tokens_are_refused(self):
        for token in ("nonsense", signing.dumps({"r": self.form_request.pk})):
            with self.subTest(token=token):
                response = self.client.get(reverse("bootcamp:form", args=[token]))
                self.assertEqual(response.status_code, 404)
                self.assertContains(response, "This link doesn't work", status_code=404)

    def test_expired_token_is_refused(self):
        token = applicant_forms.make_token(self.form_request)
        later = signing.time.time() + timedelta(days=61).total_seconds()
        with mock.patch("django.core.signing.time.time", return_value=later):
            response = self.client.get(reverse("bootcamp:form", args=[token]))
        self.assertContains(response, "This link has expired", status_code=410)

    def test_a_token_opens_only_its_own_request(self):
        other_person = person("other@example.com", "Other")
        other = services.enroll(other_person, self.flow, None)
        bootcamp.assign_session(other, self.session, self.staff)
        other_request = applicant_forms.request_form(other, Kind.COMMITMENT)
        self.client.post(self.url(), self.answers())
        self.assertTrue(FormRequest.objects.get(pk=self.form_request.pk).is_submitted)
        self.assertFalse(FormRequest.objects.get(pk=other_request.pk).is_submitted)

    def test_deleted_request_is_refused(self):
        url = self.url()
        self.form_request.delete()
        self.assertEqual(self.client.get(url).status_code, 404)


class SubmitTest(FormTestCase):
    def test_required_questions_are_enforced(self):
        q1 = self.questions[0]
        response = self.client.post(self.url(), self.answers(**{f"q{q1.pk}": ""}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please answer this question.")
        self.assertFalse(FormResponse.objects.exists())

    def test_other_needs_its_text(self):
        response = self.client.post(self.url(), self.answers(first=OTHER))
        self.assertContains(response, "Tell us more about your answer.")
        self.assertFalse(FormResponse.objects.exists())

    def test_yes_confirms_without_a_flag(self):
        url = self.url()  # tokens carry a timestamp, so make one
        response = self.client.post(url, self.answers())
        self.assertRedirects(response, url, fetch_redirect_response=False)
        answer = FormResponse.objects.get()
        self.assertFalse(answer.flagged)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.current_step.title, "Confirmed")
        self.assertTrue(bootcamp.has_committed(self.enrollment, self.session))
        self.assertContains(self.client.get(url), "Thanks, we have your answers")

    def test_no_or_other_still_submits_confirms_and_flags(self):
        q1 = self.questions[0]
        self.client.post(
            self.url(),
            self.answers(first=OTHER, **{f"q{q1.pk}_other": "I miss week two."}),
        )
        answer = FormResponse.objects.get()
        self.assertTrue(answer.flagged)
        self.assertEqual(answer.answers[0]["answer"], "Other")
        self.assertEqual(answer.answers[0]["other_text"], "I miss week two.")
        self.assertIn("Tuesday, January 12, 2027", answer.answers[0]["question_text"])
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.current_step.title, "Confirmed")
        entry = Activity.objects.get(kind="form")
        self.assertEqual(entry.to_value, "Commitment form submitted")
        self.assertIsNone(entry.actor)
        self.assertIn("Check commitment", entry.text)
        self.assertIn("Other: I miss week two.", entry.text)

        FormResponse.objects.all().delete()
        self.form_request.submitted_at = None
        self.form_request.save()
        self.client.post(self.url(), self.answers(first="No"))
        self.assertTrue(FormResponse.objects.get().flagged)

    def test_a_second_submission_is_refused(self):
        self.client.post(self.url(), self.answers())
        self.client.post(self.url(), self.answers(first="No"))
        self.assertEqual(FormResponse.objects.get().answers[0]["answer"], "Yes")
        with self.assertRaises(applicant_forms.AlreadySubmitted):
            applicant_forms.submit(self.form_request, [], False)

    def test_reopen_allows_one_more(self):
        self.client.post(self.url(), self.answers())
        applicant_forms.reopen(self.form_request, self.staff)
        self.assertFalse(FormRequest.objects.get(pk=self.form_request.pk).is_submitted)
        self.client.post(self.url(), self.answers(first="No"))
        self.assertEqual(FormResponse.objects.get().answers[0]["answer"], "No")
        self.client.post(self.url(), self.answers())
        self.assertEqual(FormResponse.objects.get().answers[0]["answer"], "No")
        # The first answers stay on the timeline
        self.assertEqual(
            list(
                Activity.objects.filter(kind="form")
                .order_by("pk")
                .values_list("to_value", flat=True)
            ),
            [
                "Commitment form submitted",
                "Commitment form reopened",
                "Commitment form submitted",
            ],
        )
        applicant_forms.reopen(self.form_request, self.staff)
        with self.assertRaises(ValidationError):
            applicant_forms.reopen(self.form_request, self.staff)

    def test_answers_keep_the_question_text_after_an_edit(self):
        self.client.post(self.url(), self.answers())
        question = self.questions[3]
        asked = question.text
        question.text = "Tell us why."
        question.save()
        self.assertEqual(FormResponse.objects.get().answers[3]["question_text"], asked)

    def test_commitment_for_a_session_they_left_isnt_shown(self):
        bootcamp.assign_session(self.enrollment, self.later, self.staff)
        response = self.client.get(self.url())
        self.assertContains(response, "This form is for another session")
        self.client.post(self.url(), self.answers())
        self.assertFalse(FormResponse.objects.exists())

    def test_a_seat_after_committing_goes_to_confirmed(self):
        # They commit to the later session while seated in this one: no move yet
        later = applicant_forms.request_form(
            self.enrollment, Kind.COMMITMENT, self.later
        )
        applicant_forms.submit(later, [], False)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.current_step.title, "Send Commitment Form")
        bootcamp.assign_session(self.enrollment, self.later, self.staff)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.current_step.title, "Confirmed")

    def test_surveys_dont_move_steps(self):
        survey = applicant_forms.request_form(self.enrollment, Kind.PRE_COURSE)
        self.client.post(self.url(survey), {})
        self.assertTrue(FormRequest.objects.get(pk=survey.pk).is_submitted)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.current_step.title, "Send Commitment Form")

    def test_scale_question(self):
        survey = applicant_forms.request_form(self.enrollment, Kind.POST_COURSE)
        questions = list(survey.template.questions.all())
        data = {f"q{q.pk}": "Fine." for q in questions[1:7]}
        response = self.client.post(
            self.url(survey), {**data, f"q{questions[0].pk}": "11"}
        )
        self.assertContains(response, "Select a valid choice")
        self.client.post(self.url(survey), {**data, f"q{questions[0].pk}": "9"})
        answer = FormResponse.objects.get()
        self.assertEqual(answer.answers[0]["answer"], 9)
        self.assertEqual(answer.answers[7]["answer"], "")
        self.assertFalse(answer.flagged)


@override_settings(DEFAULT_FROM_EMAIL="The HiredLabs Team <info@hiredlabs.org>")
class StaffActionsTest(FormTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.staff)
        EmailTemplate.objects.update_or_create(
            key="commitment_request",
            defaults={
                "subject": "Confirm your seat: boot camp starts {start_date}",
                "body": "Hi {first_name},\n\n[Fill out the form]({form_link})",
            },
        )

    def post(self, name, pk, **data):
        return self.client.post(reverse(f"bootcamp:{name}", args=[pk]), data)

    def test_email_link_sends_records_and_moves_on(self):
        self.enrollment.current_step = self.steps["Send Commitment Form"]
        self.enrollment.save()
        response = self.post("send_link", self.form_request.pk)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(events(response)["toast"]["category"], "success")
        [message] = mail.outbox
        self.assertEqual(message.to, ["pat@example.com"])
        self.assertEqual(message.reply_to, ["info@hiredlabs.org"])
        self.assertEqual(
            message.subject,
            "Confirm your seat: boot camp starts Tuesday, January 12, 2027",
        )
        token = re.search(r"/bootcamp/form/([^/]+)/", message.body).group(1)
        self.assertEqual(applicant_forms.read_token(token), (self.form_request, False))
        self.assertTrue(message.body.startswith("Hi Pat,"))
        self.form_request.refresh_from_db()
        self.assertIsNotNone(self.form_request.sent_at)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.current_step.title, "Fill out Commitment Form")
        self.assertTrue(
            Activity.objects.filter(
                kind="email", actor=self.staff, enrollment=self.enrollment
            ).exists()
        )
        self.assertContains(response, "Resend link")

    def test_email_link_refusals(self):
        EmailTemplate.objects.all().delete()
        response = self.post("send_link", self.form_request.pk)
        self.assertEqual(response["HX-Reswap"], "none")
        self.assertIn("no email copy", events(response)["toast"]["text"])

        EmailTemplate.objects.create(key="commitment_request", subject="S", body="B")
        self.person.profile.dnc = True
        self.person.profile.save()
        response = self.post("send_link", self.form_request.pk)
        self.assertIn("can't be emailed", events(response)["toast"]["text"])
        self.assertEqual(len(mail.outbox), 0)

    def test_failed_send_is_reported(self):
        with (
            override_settings(EMAIL_BACKEND="pipeline.tests.test_mail.FailingBackend"),
            self.assertLogs("bootcamp.views", "ERROR"),
        ):
            response = self.post("send_link", self.form_request.pk)
        self.assertIn("didn't send", events(response)["toast"]["text"])
        self.form_request.refresh_from_db()
        self.assertIsNone(self.form_request.sent_at)

    def test_make_link_and_reopen(self):
        response = self.post("request_form", self.enrollment.pk, kind=Kind.PRE_COURSE)
        self.assertContains(response, "Pre-course survey")
        self.assertTrue(
            FormRequest.objects.filter(
                enrollment=self.enrollment, kind=Kind.PRE_COURSE
            ).exists()
        )
        self.client.post(self.url(), self.answers(first="No"))
        response = self.post("reopen", self.form_request.pk)
        self.assertEqual(
            events(response)["toast"]["text"], "Reopened the commitment form."
        )
        self.assertEqual(
            Activity.objects.get(to_value="Commitment form reopened").actor, self.staff
        )

    def test_mark_checked_clears_the_flag(self):
        self.client.post(self.url(), self.answers(first="No"))
        give_manage_sessions(self.staff)
        self.client.force_login(self.staff)
        session_url = reverse("bootcamp:session", args=[self.session.pk])
        self.assertContains(self.client.get(session_url), "Check commitment")
        response = self.post("clear_flag", self.form_request.pk)
        self.assertEqual(
            events(response)["toast"]["text"],
            "Marked the commitment form as checked.",
        )
        self.assertNotContains(response, "Check commitment")
        self.assertNotContains(response, "Mark checked")
        self.assertContains(response, "View answers")
        response = FormResponse.objects.get()
        self.assertFalse(response.flagged)
        self.assertEqual(response.answers[0]["answer"], "No")
        self.assertEqual(
            Activity.objects.get(to_value="Commitment form checked").actor, self.staff
        )
        self.assertNotContains(self.client.get(session_url), "Check commitment")
        # Nothing left to clear
        response = self.post("clear_flag", self.form_request.pk)
        self.assertEqual(response["HX-Reswap"], "none")
        self.assertIn("nothing to check", events(response)["toast"]["text"])

    def test_staff_only(self):
        self.client.force_login(self.person)
        self.assertEqual(self.post("reopen", self.form_request.pk).status_code, 403)
        self.assertEqual(self.post("clear_flag", self.form_request.pk).status_code, 403)
        self.client.logout()
        self.assertEqual(self.post("reopen", self.form_request.pk).status_code, 302)

    def test_panel_and_person_page_show_forms(self):
        self.client.post(self.url(), self.answers(first="No"))
        self.client.force_login(self.staff)
        panel = self.client.get(reverse("pipeline:panel", args=[self.person.pk]))
        self.assertContains(panel, f'id="bootcamp-forms-{self.enrollment.pk}"')
        self.assertContains(panel, "Check commitment")
        self.assertContains(panel, "View answers")
        self.assertContains(panel, "Reopen")
        self.assertContains(panel, "Mark checked")
        page = self.client.get(reverse("staff_person", args=[self.person.pk]))
        self.assertContains(page, "Check commitment")
        self.assertContains(page, "Make link")  # the surveys aren't requested yet
        # Withdrawing is refused once their session has started
        before_start = at(self.session.start_date - timedelta(days=7))
        with mock.patch("django.utils.timezone.now", return_value=before_start):
            services.set_status(self.enrollment, "withdrawn", self.staff)
        self.enrollment.refresh_from_db()
        applicant_forms.add_form_requests([self.enrollment])
        self.assertEqual(
            self.enrollment.requestable_kinds,
            [(Kind.POST_COURSE, "Post-course survey")],
        )


class AdminTest(FormTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(
            User.objects.create_superuser("admin@example.com", "admin@example.com", "x")
        )

    def test_pages_load_and_sent_forms_cant_be_deleted(self):
        self.client.post(self.url(), self.answers())
        for url in (
            reverse("admin:bootcamp_formtemplate_changelist"),
            reverse("admin:bootcamp_formtemplate_change", args=[self.commitment.pk]),
            reverse("admin:bootcamp_formrequest_changelist"),
            reverse("admin:bootcamp_formrequest_change", args=[self.form_request.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        page = self.client.get(
            reverse("admin:bootcamp_formrequest_change", args=[self.form_request.pk])
        )
        self.assertContains(page, "To get a developer job.")
        self.assertEqual(
            self.client.get(
                reverse("admin:bootcamp_formtemplate_delete", args=[self.commitment.pk])
            ).status_code,
            403,
        )
