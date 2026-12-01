from django.apps import apps as global_apps
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

BEFORE = [("userprofile", "0025_service_branch_default_none")]
AFTER = [("userprofile", "0027_remove_profile_bootcamp")]


class BootcampToWantsBootCampTest(TransactionTestCase):
    """IDEA-011 S1: the old bootcamp answer carries over to wants_boot_camp"""

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_bootcamp_copied_and_column_removed(self):
        executor = MigrationExecutor(connection)
        executor.migrate(BEFORE)
        old = executor.loader.project_state(BEFORE).apps
        User = old.get_model("auth", "User")
        Profile = old.get_model("userprofile", "Profile")
        Profile.objects.create(
            user=User.objects.create(username="yes@example.com"), bootcamp=True
        )
        Profile.objects.create(
            user=User.objects.create(username="no@example.com"), bootcamp=False
        )

        executor = MigrationExecutor(connection)
        executor.migrate(AFTER)
        Profile = global_apps.get_model("userprofile", "Profile")
        self.assertTrue(
            Profile.objects.get(user__username="yes@example.com").wants_boot_camp
        )
        self.assertFalse(
            Profile.objects.get(user__username="no@example.com").wants_boot_camp
        )
        self.assertFalse(any(f.name == "bootcamp" for f in Profile._meta.get_fields()))
