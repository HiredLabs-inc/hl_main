"""The commitment form and the pre- and post-course surveys, from
docs/designs/reference/boot-camp-forms.md (design §3.7). Staff edit them in
admin afterwards."""

from django.db import migrations

YES_NO = "Yes\nNo"
INTRO_CONTACT = "Please send any questions to info@hiredlabs.org."

FORMS = [
    {
        "kind": "commitment",
        "title": "Coding boot camp commitment form",
        "intro": "Thank you for expressing interest in attending Hired Labs' "
        "Coding Boot Camp. We'd like to confirm the details below before adding "
        "you to the roster.\n\n" + INTRO_CONTACT,
        "questions": [
            {
                "text": "Classes will start on {start_date} and will be held on "
                "{schedule} until {end_date} (6 weeks). Can you commit to "
                "attending all sessions?",
                "kind": "choice",
                "choices": YES_NO,
                "allow_other": True,
                "expected": "Yes",
            },
            {
                "text": "Classes will be conducted via Zoom. Are you able to "
                "commit to participating in virtual classes?",
                "kind": "choice",
                "choices": YES_NO,
                "allow_other": True,
                "expected": "Yes",
            },
            {
                "text": "All classes will be done via Zoom, but may be held in "
                "different locations around the Bay Area. Would you be "
                "interested in attending in person?",
                "kind": "choice",
                "choices": "Yes\nNo\nMaybe",
            },
            {
                "text": "Why are you interested in coding boot camp?",
                "kind": "paragraph",
            },
        ],
    },
    {
        "kind": "pre_course",
        "title": "Pre-course survey",
        "intro": "We'd like to know more about your goals and expectations. "
        "Please fill out this survey before our first day of class, "
        "{start_date}.\n\nAll questions are optional.",
        "questions": [
            {"text": text, "kind": "paragraph", "required": False}
            for text in (
                "What is your experience with computer programming?",
                "What do you hope to get out of this course?",
                "How do you feel about learning to code?",
                "What challenges do you anticipate during the course?",
                "Are there any specific skills or topics you hope the course "
                "will cover?",
                "Is there anything else you'd like to share?",
            )
        ],
    },
    {
        "kind": "post_course",
        "title": "Post-course survey",
        "intro": "Thank you for enrolling in coding boot camp! Even if you did "
        "not attend class, we want your feedback to understand how we can "
        "improve.\n\nPlease feel free to reach out to us at any time via email "
        "at info@hiredlabs.org if you'd like to share any additional feedback, "
        "or have any questions.",
        "questions": [
            {
                "text": "How likely are you to recommend Hired Labs' coding boot "
                "camp to a friend or colleague?",
                "kind": "scale",
                "scale_min": 1,
                "scale_max": 10,
                "scale_min_label": "Not likely",
                "scale_max_label": "Very likely",
            },
            *(
                {"text": text, "kind": "paragraph"}
                for text in (
                    "Why did you choose that rating?",
                    "Did the course meet your expectations? Why or why not?",
                    "What, if anything, did you gain from the course?",
                    "What are you frustrated with, or what remains unresolved? "
                    "How will you pursue this?",
                    "What did we do well?",
                    "What could be improved?",
                )
            ),
            {
                "text": "Is there anything else you want to tell us?",
                "kind": "paragraph",
                "required": False,
            },
        ],
    },
]


def seed(apps, schema_editor):
    FormTemplate = apps.get_model("bootcamp", "FormTemplate")
    Question = apps.get_model("bootcamp", "Question")
    for form in FORMS:
        if FormTemplate.objects.filter(kind=form["kind"]).exists():
            continue
        template = FormTemplate.objects.create(
            kind=form["kind"], title=form["title"], intro=form["intro"], active=True
        )
        for order, question in enumerate(form["questions"], start=1):
            Question.objects.create(template=template, order=order, **question)


def unseed(apps, schema_editor):
    FormTemplate = apps.get_model("bootcamp", "FormTemplate")
    FormTemplate.objects.filter(
        title__in=[form["title"] for form in FORMS], requests__isnull=True
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("bootcamp", "0004_forms")]

    operations = [migrations.RunPython(seed, unseed)]
