"""Django settings shared by every environment."""

import os
from pathlib import Path

from environ import Env

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = Env()

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/4.1/howto/deployment/checklist/

# True only on Cloud Run (cloud.py); gates Cloud Tasks and token checks
PRODUCTION = False


ALLOWED_HOSTS = ["*"]
MEDIA_URL = "media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media/")
# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # needed for allauth
    "django.contrib.sites",
    # third party
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    # hiredlabs apps
    "cold_apply.apps.ColdApplyConfig",
    "pipeline.apps.PipelineConfig",
    "bootcamp.apps.BootcampConfig",
    "rates.apps.RatesConfig",
    "releases.apps.ReleasesConfig",
    "resume.apps.ResumeConfig",
    "userprofile.apps.UserprofileConfig",
    "background_tasks.apps.BackgroundTasksConfig",
    "hlagents.apps.HlagentsConfig",
    "frontend.apps.FrontendConfig",
]


MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Custom middleware
    # "hl_main.middleware.RegionMiddleware",
]


# for django_debug_toolbar

ROOT_URLCONF = "hl_main.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.media",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "userprofile.context_processors.public_site",
            ],
            "builtins": [
                "frontend.templatetags.breadcrumbs",
            ],
        },
    },
]

WSGI_APPLICATION = "hl_main.wsgi.application"

# Database
# https://docs.djangoproject.com/en/4.1/ref/settings/#databases


# SESSION_ENGINE = "django.contrib.sessions.backends.cache"

# Caching
# https://docs.djangoproject.com/en/4.1/topics/cache/#setting-up-the-cache

# Password validation
# https://docs.djangoproject.com/en/4.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",  # noqa: E501
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Path to machine learning and natural language processing scripts and models
ML_MODELS_PATH = os.path.join(
    BASE_DIR, "resume_parser/static/scripts/resume_parser/final_models/"
)
ENTITIES_PATH = os.path.join(
    BASE_DIR, "resume_parser/static/scripts/resume_parser/entities/"
)

# Internationalization
# https://docs.djangoproject.com/en/4.1/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "America/Los_Angeles"

USE_I18N = True

USE_TZ = True

# Off: raw ids in templates (option values, hx-vals, element ids) must not
# render as "1,234".
USE_THOUSAND_SEPARATOR = False

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/4.1/howto/static-files/


STATICFILES_DIRS = (
    os.path.join(BASE_DIR, "static/"),
    BASE_DIR / "frontend" / "build" / "static",
)

STATIC_URL = "static/"
RESUME_OUT_PATH = os.path.join(BASE_DIR, "resume_parser/static/output/")

# Default primary key field type
# https://docs.djangoproject.com/en/4.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# LOGIN_REDIRECT_URL = "staff"
# LOGIN_URL = "userprofile:login"


# DJANGO ALLAUTH CONFIG
SITE_ID = 1

AUTHENTICATION_BACKENDS = [
    # Needed to login by username in Django admin, regardless of `allauth`
    "django.contrib.auth.backends.ModelBackend",
    # `allauth` specific authentication methods, such as login by e-mail
    "allauth.account.auth_backends.AuthenticationBackend",
]
ACCOUNT_AUTHENTICATION_METHOD = "email"
ACCOUNT_EMAIL_REQUIRED = True
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_USERNAME_REQUIRED = False
ACCOUNT_EMAIL_VERIFICATION = "optional"
ACCOUNT_PASSWORD_MIN_LENGTH = 8
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True
ACCOUNT_LOGIN_ON_PASSWORD_RESET = True
ACCOUNT_SESSION_REMEMBER = True

# Signup itself is userprofile.signup (allauth signup is closed in the adapter).
ACCOUNT_FORMS = {
    "reset_password": "userprofile.forms.BotCheckedResetPasswordForm",
}

LOGIN_REDIRECT_URL = "userprofile:user_home"

ACCOUNT_ADAPTER = "hl_main.adapter.CustomAccountAdapter"

# Cloudflare Turnstile (bot check on signup, password reset and contact forms).
# Defaults are Cloudflare's always-pass test keys; cloud.py requires real ones.
# Base of links in emails sent outside a request (the send_signup_reminders command).
PUBLIC_BASE_URL = env("PUBLIC_BASE_URL", default="http://localhost:8000")

TURNSTILE_SITE_KEY = env("TURNSTILE_SITE_KEY", default="1x00000000000000000000AA")
TURNSTILE_SECRET_KEY = env(
    "TURNSTILE_SECRET_KEY", default="1x0000000000000000000000000000000AA"
)

# Where comments from the contact form are emailed (userprofile.views.contact).
COMMENT_NOTIFICATION_EMAILS = ["info@hiredlabs.org"]

# Boot camp automation.
# The kill switch stops every boot camp email, to applicants and partners.
BOOTCAMP_AUTOMATION_ENABLED = env.bool("BOOTCAMP_AUTOMATION_ENABLED", default=False)
BOOTCAMP_REPLY_TO = "info@hiredlabs.org"
# Partners with this many bounces or more get no outreach
BOOTCAMP_PARTNER_MAX_BOUNCES = 3
# Partner emails sent per run of send_bootcamp_messages
BOOTCAMP_PARTNER_BATCH = 50
BOOTCAMP_DISCORD_URL = "https://discord.gg/at8z4NE2ZR"

# hlagents provider keys are read from the env var named by each
# ProviderConfig.secret_env.
# The env vars a ProviderConfig may name as its key. The key is sent to the
# provider's base_url, so the settings page can't point at other secrets.
HLAGENTS_PROVIDER_SECRETS = ["OLLAMA_API_KEY"]
# Their values; cloud.py rebuilds this after loading the app secret.
HLAGENTS_PROVIDER_KEYS = {
    name: env(name, default="") for name in HLAGENTS_PROVIDER_SECRETS
}
# Seconds an agent run may take. Cloud Tasks waits 10 minutes before retrying a
# task, and the worker only starts queued runs, so a retry can't run one twice.
HLAGENTS_RUN_TIME_LIMIT = 480
# Seconds one model call in a run may take, or less if the run has less time left.
HLAGENTS_CALL_TIME_LIMIT = 120
# A run still Running this many seconds after its last save was killed with the
# worker's request (its Cloud Run timeout, infra/terraform/modules/hl-env/main.tf),
# and is marked Failed.
HLAGENTS_STALE_RUN_AFTER = 900

# Gemini on Vertex AI, the hlagents "gemini" provider.
# GEMINI_MODEL only seeds the resume tasks (hlagents 0008); after that each task's
# model is chosen in /agents/settings/. GEMINI_LOCATION is the default location
# for a Gemini provider (models aren't served from us-west1 for our projects).
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-3.8-flash")
GEMINI_LOCATION = env("GEMINI_LOCATION", default="global")
