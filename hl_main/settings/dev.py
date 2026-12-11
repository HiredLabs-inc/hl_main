from .base import *

SECRET_KEY = "doesntmatterdfklmasdlkfmsdaf"
GCP_PROJECT_ID = env("GCP_PROJECT_ID", default="")
VA_API_KEY = env("VA_API_KEY", default=None)

# MEDIA_ROOT = os.path.join(BASE_DIR, "media/")
# MEDIA_URL = "media/"
DEBUG = True

INSTALLED_APPS += ["debug_toolbar", "django_extensions", "django_browser_reload"]
INTERNAL_IPS = ["127.0.0.1"]
MIDDLEWARE += [
    "debug_toolbar.middleware.DebugToolbarMiddleware",
    "django_browser_reload.middleware.BrowserReloadMiddleware",
]


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "postgres",
        "USER": "postgres",
        "PASSWORD": "postgres",
        "HOST": env("POSTGRES_HOST", default="db"),
    }
}

STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "main_static/")

# MEDIA_ROOT = os.path.join(BASE_DIR, "tmp/")

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
ACCOUNT_LOGIN_ATTEMPTS = None

# Writes to stdout instead of sending; only for development
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
#
# EMAIL_HOST = "smtp.gmail.com"
# EMAIL_PORT = 587
# EMAIL_USE_TLS = True
# DEFAULT_FROM_EMAIL = "info@hiredlabs.org"
# EMAIL_HOST_USER = env("EMAIL_HOST_USER")
# EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")

# CACHES = {
#     "default": {
#         "BACKEND": "django.core.cache.backends.dummy.DummyCache",
#     }
# }

# del TEMPLATES[0]["APP_DIRS"]
# TEMPLATES[0]["OPTIONS"]["loaders"] = [
#     "django.template.loaders.filesystem.Loader",
#     "django.template.loaders.app_directories.Loader",
# ]
