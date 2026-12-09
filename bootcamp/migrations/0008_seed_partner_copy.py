"""Seed the partner emails' copy. Staff edit it in admin afterwards; copy
already saved for a touchpoint is left alone."""

from django.db import migrations

COPY = {
    "partner_announcement": (
        "Free online coding boot camp starting {start_date}",
        """\
Hello, valued community partners,

We're thrilled to announce our next free coding boot camp, starting **{start_date}**, and we hope you'll help us spread the word to the people you serve!

The boot camp is completely free, fully online, and open to **U.S. military veterans and people who have been incarcerated**. Classes meet {schedule} for six weeks, and no coding experience is needed. Veterans who served as enlisted (E-1 to E-9) get priority enrollment. Commissioned and warrant officers are welcome to apply and are enrolled as space becomes available.

More details and the sign-up form are on our website, [hiredlabs.org]({signup_url}), and in the attached flyer. If you qualify yourself, we encourage you to sign up, too!

We're happy to answer any questions you have.

Thank you!

The Hired Labs team""",
    ),
    "partner_reminder_2w": (
        "Two weeks to go: free coding boot camp starts {start_date}",
        """\
Hello again, valued community partners,

We're just two weeks away from the start of our next coding boot camp, and we're excited to see the interest growing! The session begins on **{start_date}**, and we're still accepting applications from U.S. military veterans and people who have been incarcerated.

If you know someone who wants to build skills in coding and technology, please share this opportunity with them. The boot camp is fully online, free, and designed to help people start careers in tech. Enlisted veterans (E-1 to E-9) still get priority enrollment, and commissioned and warrant officers are welcome to apply for the waitlist.

Details and the sign-up form are at [hiredlabs.org]({signup_url}), along with the attached flyer.

Thanks again for your support!

The Hired Labs team""",
    ),
    "partner_reminder_1w": (
        "One week to go: free coding boot camp starts {start_date}",
        """\
Dear valued community partners,

With one week until our coding boot camp starts on {start_date}, we wanted to send a final reminder! We're still accepting applications from U.S. military veterans and people who have been incarcerated who are looking to jump-start a career in tech.

Please share this free, online boot camp with anyone in your network who qualifies. Enlisted veterans (E-1 to E-9) get priority enrollment, and commissioned and warrant officers can apply for the waitlist.

All the program information and the sign-up form are at [hiredlabs.org]({signup_url}). Don't hesitate to reach out if you have any questions. We appreciate your help spreading the word!

Best regards,

The Hired Labs team""",
    ),
}


def seed(apps, schema_editor):
    EmailTemplate = apps.get_model("bootcamp", "EmailTemplate")
    for key, (subject, body) in COPY.items():
        EmailTemplate.objects.get_or_create(
            key=key, defaults={"subject": subject, "body": body}
        )


def unseed(apps, schema_editor):
    EmailTemplate = apps.get_model("bootcamp", "EmailTemplate")
    for key, (subject, body) in COPY.items():
        EmailTemplate.objects.filter(key=key, subject=subject, body=body).delete()


class Migration(migrations.Migration):
    dependencies = [("bootcamp", "0007_partner_outreach_started_at")]

    operations = [migrations.RunPython(seed, unseed)]
