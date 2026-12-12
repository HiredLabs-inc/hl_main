"""Cloud Run runtime details used by settings/cloud.py.

Each service has a legacy hashed URL, from the app secret, and a deterministic
one derived here, so both work without editing the secret.
"""

import logging
import urllib.request

logger = logging.getLogger(__name__)

METADATA_URL = (
    "http://metadata.google.internal/computeMetadata/v1/project/numeric-project-id"
)


def _project_number():
    request = urllib.request.Request(
        METADATA_URL, headers={"Metadata-Flavor": "Google"}
    )
    with urllib.request.urlopen(request, timeout=2) as response:
        return response.read().decode().strip()


def deterministic_host(service, region):
    """Host of this service's deterministic URL, or None outside a service.

    Args:
        service: K_SERVICE, which Cloud Run sets for services but not jobs.
    """
    if not service or not region:
        return None
    try:
        number = _project_number()
    except OSError:
        logger.warning(
            "Could not read the project number from the metadata server", exc_info=True
        )
        return None
    return f"{service}-{number}.{region}.run.app"
