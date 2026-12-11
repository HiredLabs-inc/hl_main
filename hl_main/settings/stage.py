# Kept so existing DJANGO_SETTINGS_MODULE=hl_main.settings.stage deployments keep working.
from .cloud import *

# The legacy stage database uses django.contrib.sites id 2, whatever the secret says.
SITE_ID = 2
