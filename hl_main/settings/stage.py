# Kept for deployments that still set DJANGO_SETTINGS_MODULE to this module.
from .cloud import *

# The legacy stage database uses django.contrib.sites id 2, whatever the secret says.
SITE_ID = 2
