"""Turning staff-edited copy into an email.

Copy is plain text with light Markdown. Placeholders are written {name}, and
{{ and }} give literal braces. Only plain names are placeholders, filled from a
dict, so copy can't reach into objects the way str.format can.
"""

import html
import re
from dataclasses import dataclass

import markdown
from django.template.loader import render_to_string

TOKEN = re.compile(r"\{\{|\}\}|\{([a-z_]+)\}|[{}]")
GREETING_FALLBACK = "there"


class CopyError(ValueError):
    pass


def placeholders_in(text: str) -> list:
    """The placeholder names text uses, in order. Raises CopyError for a brace
    that isn't part of a placeholder or a {{ or }} pair."""
    names = []
    for match in TOKEN.finditer(text):
        token = match.group(0)
        if token in ("{{", "}}"):
            continue
        if match.group(1) is None:
            raise CopyError(
                f'Stray "{token}" at character {match.start() + 1}. Write '
                f"{token}{token} for a literal brace, or use a placeholder such "
                "as {first_name}."
            )
        names.append(match.group(1))
    return names


def check(text: str, allowed) -> list:
    """Error messages for text: stray braces and placeholders not in allowed"""
    try:
        names = placeholders_in(text)
    except CopyError as error:
        return [str(error)]
    unknown = sorted(set(names) - set(allowed))
    return [
        f"Unknown placeholder {{{name}}}. Allowed: "
        + ", ".join(f"{{{a}}}" for a in allowed)
        for name in unknown
    ]


def fill(text: str, values: dict, escape: bool = False) -> str:
    """text with each placeholder replaced by its value (missing ones by ""). With
    escape, the text around placeholders and the values are HTML-escaped."""

    def literal(part):
        return html.escape(part, quote=False) if escape else part

    out = []
    position = 0
    for match in TOKEN.finditer(text):
        out.append(literal(text[position : match.start()]))
        token = match.group(0)
        if token in ("{{", "}}"):
            out.append(token[0])
        elif match.group(1) is not None:
            value = str(values.get(match.group(1), ""))
            out.append(html.escape(value) if escape else value)
        else:
            out.append(literal(token))
        position = match.end()
    out.append(literal(text[position:]))
    return "".join(out)


@dataclass
class RenderedEmail:
    subject: str
    text: str
    html: str


def render(subject: str, body: str, values: dict, partner: bool = False, **layout):
    """Fill subject and body into the email layout (bootcamp/email/base.*).
    partner adds the opt-out line, linking to layout["unsubscribe_url"]."""
    values = dict(values)
    if "first_name" in values and not values["first_name"]:
        values["first_name"] = GREETING_FALLBACK
    context = {"partner": partner, **layout}
    # An empty placeholder on a line of its own leaves extra blank lines
    text_body = re.sub(r"\n{3,}", "\n\n", fill(body, values).strip())
    html_body = markdown.markdown(fill(body, values, escape=True).strip())
    return RenderedEmail(
        subject=" ".join(fill(subject, values).split()),
        text=render_to_string(
            "bootcamp/email/base.txt", {**context, "body": text_body}
        ).strip()
        + "\n",
        html=render_to_string(
            "bootcamp/email/base.html", {**context, "body": html_body}
        ),
    )
