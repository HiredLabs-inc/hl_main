"""Settings for `collectstatic` during `docker build`; needs no secrets.

Static settings must match cloud.py.
"""

import os

from .base import *

SECRET_KEY = "build-only-not-secret"
STATIC_ROOT = os.path.join(BASE_DIR, "main_static/")
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
}
