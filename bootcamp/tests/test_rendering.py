from django.test import SimpleTestCase

from bootcamp import touchpoints
from bootcamp.rendering import CopyError, check, fill, placeholders_in, render


class PlaceholderTest(SimpleTestCase):
    def test_names_and_literal_braces(self):
        self.assertEqual(
            placeholders_in("Hi {first_name}, {{not_one}} starts {start_date}"),
            ["first_name", "start_date"],
        )

    def test_stray_brace(self):
        for text in ("Hi {first_name", "Hi first_name}", "{First}", "{a.b}"):
            with self.subTest(text=text), self.assertRaises(CopyError):
                placeholders_in(text)

    def test_check_names_unknown_placeholders(self):
        self.assertEqual(check("Hi {first_name}", ("first_name",)), [])
        [error] = check("Hi {first_nmae}", ("first_name",))
        self.assertIn("Unknown placeholder {first_nmae}", error)
        self.assertIn("Allowed: {first_name}", error)
        [error] = check("Hi {", ("first_name",))
        self.assertIn('Stray "{"', error)

    def test_fill(self):
        self.assertEqual(
            fill("{a} and {{b}} and {missing}", {"a": "<x>"}), "<x> and {b} and "
        )
        self.assertEqual(
            fill("**{a}** & {{b}}", {"a": "<x>"}, escape=True),
            "**&lt;x&gt;** &amp; {b}",
        )

    def test_every_touchpoint_has_sample_values(self):
        for touchpoint in touchpoints.TOUCHPOINTS:
            for name in touchpoint.placeholders:
                self.assertIn(name, touchpoints.SAMPLE_VALUES, touchpoint.key)


class RenderTest(SimpleTestCase):
    def test_text_and_html(self):
        email = render(
            "Starts {start_date}",
            "Hi {first_name},\n\n**Bring** a laptop:\n\n"
            "- charger\n- [Zoom]({meeting_url})",
            {
                "first_name": "Alex",
                "start_date": "Jan 12",
                "meeting_url": "https://zoom.us/j/1?a=1&b=2",
            },
        )
        self.assertEqual(email.subject, "Starts Jan 12")
        self.assertTrue(email.text.startswith("Hi Alex,\n\n**Bring** a laptop:"))
        self.assertIn("Questions? Reply to this email.", email.text)
        self.assertNotIn("Unsubscribe", email.text)
        self.assertIn("<strong>Bring</strong>", email.html)
        self.assertIn("<li>charger</li>", email.html)
        self.assertIn('<a href="https://zoom.us/j/1?a=1&amp;b=2">Zoom</a>', email.html)

    def test_values_are_escaped_in_html(self):
        email = render("Hi", "Hi {first_name}", {"first_name": "<script>x</script>"})
        self.assertNotIn("<script>", email.html)
        self.assertIn("&lt;script&gt;", email.html)
        self.assertIn("Hi <script>x</script>", email.text)

    def test_staff_html_is_shown_as_text(self):
        email = render("Hi", "<b>bold</b>", {})
        self.assertIn("&lt;b&gt;bold&lt;/b&gt;", email.html)

    def test_greeting_fallback(self):
        email = render("Hi", "Hi {first_name},", {"first_name": ""})
        self.assertTrue(email.text.startswith("Hi there,"))

    def test_partner_opt_out_line(self):
        email = render(
            "Hi", "Hello", {}, partner=True, unsubscribe_url="https://x.test/u/1/"
        )
        self.assertIn("Unsubscribe: https://x.test/u/1/", email.text)
        self.assertIn('<a href="https://x.test/u/1/">Unsubscribe</a>', email.html)

    def test_subject_is_one_line(self):
        self.assertEqual(render("A\n{x}", "b", {"x": "c\nd"}).subject, "A c d")
