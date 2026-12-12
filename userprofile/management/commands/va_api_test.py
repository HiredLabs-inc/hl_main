from django.contrib.auth import get_user_model
from django.core.management import BaseCommand

from userprofile.va_api import confirm_veteran_status


class Command(BaseCommand):
    help = "Check the first user's veteran status against the VA sandbox API."

    def handle(self, *args, **options):
        user = get_user_model().objects.first()
        self.stdout.write(str(confirm_veteran_status(user)))
