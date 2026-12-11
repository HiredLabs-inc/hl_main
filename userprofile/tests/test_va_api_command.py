from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from cold_apply.tests.factories import UserFactory


class VaApiTestCommandTest(TestCase):
    def test_checks_the_first_user(self):
        user = UserFactory()
        out = StringIO()
        with mock.patch(
            "userprofile.management.commands.va_api_test.confirm_veteran_status",
            return_value=True,
        ) as confirm:
            call_command("va_api_test", stdout=out)
        confirm.assert_called_once_with(user)
        self.assertEqual(out.getvalue().strip(), "True")
