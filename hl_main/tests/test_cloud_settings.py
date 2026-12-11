import importlib
import os
import sys
from unittest import mock

from django.test import SimpleTestCase

SECRET = """
DJANGO_SECRET_KEY=test-secret
VA_API_KEY=va
TURNSTILE_SITE_KEY=site
TURNSTILE_SECRET_KEY=turnstile
SITE_ID=1
GCP_REGION=us-west1
GCP_TASK_QUEUE=queue
GCP_SERVICE_ACCOUNT=sa@example.com
GCP_CLOUDSQL_DB_NAME=db
GCP_CLOUDSQL_PRIVATE_IP=10.0.0.1
GCP_CLOUDSQL_USER=user
GCP_CLOUDSQL_PASSWORD=pw
GS_BUCKET_NAME=bucket
OLLAMA_API_KEY=ollama-key
"""


def load(module, environ):
    """Import a cloud settings module fresh, with Secret Manager returning SECRET."""
    client = mock.Mock()
    client.access_secret_version.return_value.payload.data = SECRET.encode()
    for name in ("hl_main.settings.cloud", "hl_main.settings.stage", module):
        sys.modules.pop(name, None)
    env = {"GCP_PROJECT_ID": "project", "GCP_SECRETS_NAME": "app-env", **environ}
    with (
        mock.patch.dict(os.environ, env, clear=True),
        mock.patch(
            "google.cloud.secretmanager.SecretManagerServiceClient",
            return_value=client,
        ),
        mock.patch("hl_main.cloudrun._project_number", return_value="123"),
    ):
        try:
            return importlib.import_module(module)
        finally:
            for name in ("hl_main.settings.cloud", "hl_main.settings.stage", module):
                sys.modules.pop(name, None)


class CloudSettingsTest(SimpleTestCase):
    def test_provider_keys_come_from_the_secret(self):
        settings = load("hl_main.settings.cloud", {})
        self.assertEqual(
            settings.HLAGENTS_PROVIDER_KEYS, {"OLLAMA_API_KEY": "ollama-key"}
        )

    def test_deterministic_host_is_allowed_on_a_cloud_run_service(self):
        settings = load("hl_main.settings.cloud", {"K_SERVICE": "hl-stage-web"})
        self.assertIn("hl-stage-web-123.us-west1.run.app", settings.ALLOWED_HOSTS)

    def test_no_deterministic_host_outside_cloud_run(self):
        settings = load("hl_main.settings.cloud", {})
        self.assertFalse(any(h.endswith(".run.app") for h in settings.ALLOWED_HOSTS))

    def test_stage_uses_site_2_whatever_the_secret_says(self):
        self.assertEqual(load("hl_main.settings.cloud", {}).SITE_ID, 1)
        self.assertEqual(load("hl_main.settings.stage", {}).SITE_ID, 2)
