"""Seed the applicant emails' copy. Staff edit it in admin afterwards; copy
already saved for a touchpoint is left alone."""

from django.db import migrations

CONFIRMATION_ABOUT = """\
---

**Who this course is for**

This course is for people who have **little or no coding experience**, and who may not have a device of their own. All our work is done in free, browser-based tools, so you can use any computer with internet access.

Because the course is aimed at people at the very beginning of their coding journey, **if you already know how to write code, this course may not be for you.** You're still welcome to join, but if you already know the basics of programming and have some experience with Python, the course may not challenge you. **We'll be teaching the absolute basics of computer programming.**

**Devices and systems**

You don't need any particular system. We use only browser-based tools, so you'll need internet access, but it doesn't matter what kind of computer you use.

This is a hands-on course, so phones and tablets aren't recommended. We'll build a simple web application from scratch, and that's hard on a small screen.

Classes are held on Zoom, and a quiet place to focus is essential. We ask everyone to turn on their camera and take part fully with their classmates. This isn't a course you can listen to in the background while doing other things.

Some tools ask you to create an account, and many have paid options. **You won't pay for anything in this course.**

*All we ask is your participation and your feedback!*

**Other Hired Labs services**

If you also asked for help with your resume and job search when you signed up, we'll be in touch about meeting one-on-one. It's free too, but separate from the boot camp, and it doesn't affect your place in it. If you didn't, you can add it any time from your profile.

**Course conduct**

We're all adult professionals, meeting to learn **computer programming only**. We're not meeting to discuss political beliefs, current events, or anything other than programming.

We're not robots, so we can talk to each other like humans, but all conduct must stay professional.

We all bring different knowledge and experiences. We won't tolerate condescending or demeaning conduct toward instructors or other students. We help each other learn through patience and kindness.

Any unprofessional behavior will result in removal from the course."""

COMMITMENT_SUBJECT = "Confirm your seat: coding boot camp starts {start_date}"

COPY = {
    "waitlist_welcome": (
        "Your coding boot camp application",
        """\
Thank you for your interest in Hired Labs' coding boot camp! At Hired Labs, we help veterans and people who have been incarcerated find meaningful work.

We've received your application, and you're approved to take part at no cost. There isn't a cohort open for registration right now, so you're on our priority list for the next one.

When the next start date is set, we'll email you a short commitment form to confirm your seat.""",
    ),
    "waitlist_checkin": (
        "You're still on our coding boot camp list",
        """\
Hello {first_name},

Just checking in: you're still on our list for Hired Labs' free coding boot camp. We'll email you a commitment form as soon as the next start date is set.

If you're no longer interested, or anything has changed, just reply to this email and let us know.""",
    ),
    "commitment_request": (
        COMMITMENT_SUBJECT,
        """\
Thank you for your interest in Hired Labs' coding boot camp! We've reviewed your application and have determined that you're qualified to take part at no cost.

To secure your roster spot, please fill out this [commitment form]({form_link}).""",
    ),
    "commitment_reminder": (
        COMMITMENT_SUBJECT,
        """\
Hello again, and thank you for your interest in Hired Labs' coding boot camp! We've reviewed your application and have determined that you're qualified to take part at no cost.

To secure your roster spot, please fill out this [commitment form]({form_link}).""",
    ),
    "commitment_final": (
        COMMITMENT_SUBJECT,
        """\
Hello! This is a gentle reminder to submit your commitment form for Hired Labs' coding boot camp! We still haven't gotten your submission.

To secure your roster spot, please fill out this [commitment form]({form_link}).

Kindly be advised that the boot camp will start tomorrow. This is your last chance to register.""",
    ),
    "confirmation": (
        "You're enrolled: coding boot camp starts {start_date}",
        """\
Thank you for signing up for Hired Labs' coding boot camp, starting **{start_date}**!

- **When:** {schedule}, through {end_date}
- **Where:** online, on Zoom: {meeting_url}

A calendar invite for every class is attached, or you can [add the classes to Google Calendar]({calendar_link}). Your instructor will follow up with more details as the start date gets closer. In the meantime, reach out if you have any questions.

We're looking forward to seeing you on {start_date}!

"""
        + CONFIRMATION_ABOUT,
    ),
    "countdown_4w": (
        "Four weeks until coding boot camp",
        """\
Hello {first_name},

Coding boot camp starts in four weeks, on **{start_date}**. Classes meet {schedule}, through {end_date}.

Your seat is confirmed, and there's nothing you need to do right now. We'll send more details as the start date gets closer.""",
    ),
    "pre_course_info": (
        "Getting ready for coding boot camp",
        """\
Hello {first_name},

Coding boot camp starts in two weeks, on **{start_date}**. Here's how to get ready.

**What to set up**

- A computer with internet access. Any kind works, because we use only browser-based tools. Phones and tablets are too small for the hands-on work.
- A free [PythonAnywhere](https://www.pythonanywhere.com/) account, if you'd like to sign up early. We'll also make time in the first class to sign up.
- Zoom, in your browser or the Zoom app. The class link is {meeting_url}

**What to expect**

Classes meet {schedule}, through {end_date}. Every class is hands-on: your instructor types commands, and you type along in your own PythonAnywhere account. Plan for a quiet place where you can turn on your camera and take part.

You won't pay for anything in this course.""",
    ),
    "pre_course_survey": (
        "Coding boot camp starts {start_date}: a quick survey",
        """\
Hello {first_name},

We're thrilled to have you join us on {start_date} at {start_time} on Zoom for day 1 of coding boot camp! When you have a minute, please fill out this [pre-course survey]({form_link}) to help us better understand your goals and expectations for the course.

The calendar invite we sent with your confirmation has the Zoom link to join. Your instructor will also reach out before the first class with more details and ways to contact them directly.

If you have any questions or concerns, please let us know!

Best regards,

The Hired Labs team""",
    ),
    "countdown_1w": (
        "One week until coding boot camp",
        """\
Hello {first_name},

Coding boot camp starts one week from today, on **{start_date}** at {start_time}.

Join the first class on Zoom: {meeting_url}

The link is the same for every class, and it's in the calendar invite we sent with your confirmation.""",
    ),
    "countdown_3d": (
        "Three days until coding boot camp",
        """\
Hello {first_name},

Coding boot camp starts in three days, on **{start_date}** at {start_time}. Here's a quick checklist:

- A computer with internet access (phones and tablets aren't recommended)
- An up-to-date web browser, such as Chrome, Firefox, Edge or Safari
- A quiet place where you can turn on your camera
- The Zoom link: {meeting_url}

{survey_line}""",
    ),
    "instructor_intro": (
        "Welcome to coding boot camp!",
        """\
Hello {first_name},

I'm very excited to have you join us tomorrow, {start_date}, at {start_time} on Zoom for day 1 of our coding boot camp! I'll be your instructor, and I'm looking forward to seeing you.

Join the class here: {meeting_url}. The link is also in the calendar invite we sent with your confirmation.

We'll be doing most of our work in [PythonAnywhere](https://www.pythonanywhere.com/), so if you want to sign up for a free account before class starts, you're welcome to. We'll have time during class tomorrow to sign up, so doing it in advance isn't required.

We'll be doing lots of hands-on work, so be prepared to start playing with things tomorrow. I'll be typing commands, and I hope you'll try typing them along with me in your own PythonAnywhere account.

{survey_line}

Feel free to reach out to me with any questions or concerns.

See you tomorrow!

{instructor_name}""",
    ),
    "countdown_day": (
        "Coding boot camp starts today",
        """\
Hello {first_name},

Today's the day! Coding boot camp starts today at **{start_time}**.

Join on Zoom: {meeting_url}

See you there!""",
    ),
    "post_course_survey": (
        "Tell us about coding boot camp",
        """\
Hello {first_name},

Thank you for enrolling in coding boot camp! Even if you didn't attend class, we want your feedback to understand how we can improve.

Please fill out this short [post-course survey]({form_link}).

You're welcome to reach out to us at any time if you'd like to share more feedback or have any questions.""",
    ),
    "dropout_checkin": (
        "Checking in about coding boot camp",
        """\
Hello {first_name},

How are you? I wanted to check in, and to remind you that you can watch the class recordings for as long as we keep them. You're always welcome to join us for a future class.

The next coding boot camp session {next_session}. If you'd like a seat, just reply to this email and we'll save you a spot.

If attending classes isn't for you right now, or there's just too much going on, we completely understand. Use the videos at your own pace, and stay in touch with us and others learning to code on [Discord]({discord_url}).

Learning takes more than six weeks, and we're here to support your journey!

Hope you're doing well!""",
    ),
    "session_update": (
        "Coding boot camp update: some details have changed",
        """\
Hello {first_name},

Some details for coding boot camp have changed:

{changes}

Here are the details as they are now:

- **Starts:** {start_date}
- **When:** {schedule}, through {end_date}
- **Where:** online, on Zoom: {meeting_url}

An updated calendar invite is attached, or you can [add the classes to Google Calendar]({calendar_link}).""",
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
    dependencies = [("bootcamp", "0005_seed_forms")]

    operations = [migrations.RunPython(seed, unseed)]
