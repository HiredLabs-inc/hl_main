from django.core.management.base import BaseCommand, CommandError

from bootcamp import runner
from bootcamp.models import BootCampSession


class Command(BaseCommand):
    help = (
        "Send the boot camp emails that are due, to applicants and partners, "
        "and make the step moves the schedule makes (run hourly, 8 am to 7 pm "
        "Pacific). Partner emails go in batches of BOOTCAMP_PARTNER_BATCH."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="List who would get what and which steps would move; change "
            "nothing. Works with BOOTCAMP_AUTOMATION_ENABLED off.",
        )
        parser.add_argument(
            "--session",
            type=int,
            help="Only this session (its id): the people seated in it and its "
            "partner outreach.",
        )
        parser.add_argument(
            "--as-if-enabled",
            action="store_true",
            help="With --dry-run, treat every session's applicant emails and "
            "partner outreach as switched on.",
        )

    def handle(
        self, *args, dry_run=False, session=None, as_if_enabled=False, **options
    ):
        if as_if_enabled and not dry_run:
            raise CommandError("--as-if-enabled works only with --dry-run.")
        if (
            session is not None
            and not BootCampSession.objects.filter(pk=session).exists()
        ):
            raise CommandError(f"There's no session {session}.")
        result = runner.run(
            session=session, dry_run=dry_run, assume_enabled=as_if_enabled
        )
        if not result.enabled:
            self.stdout.write(
                "Boot camp automation is off (BOOTCAMP_AUTOMATION_ENABLED); "
                "nothing sent."
            )
            return
        would = "would " if dry_run else ""
        for action in result.sent:
            self.stdout.write(f"{would}send: {action}")
        for action in result.moved:
            self.stdout.write(f"{would}move: {action}")
        for action in result.failed:
            self.stdout.write(f"failed: {action}")
        self.stdout.write(
            f"{len(result.sent)} email(s) {'due' if dry_run else 'sent'}, "
            f"{len(result.moved)} move(s), {len(result.failed)} failed"
        )
        if result.failed:
            raise CommandError(
                "Failed: " + "; ".join(str(action) for action in result.failed)
            )
