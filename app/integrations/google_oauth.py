from typing import Any, Optional

import httpx

from app.core import logging

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"

logger = logging.get_logger("integrations.google_oauth")


def verify_google_id_token(id_token: str) -> Optional[dict[str, Any]]:
    """Verify a Google ID token and return its decoded payload."""
    try:
        response = httpx.get(
            GOOGLE_TOKENINFO_URL,
            params={"id_token": id_token},
            timeout=10.0,
        )
    except httpx.HTTPError:
        logger.warning("Google token verification request failed")
        return None

    if response.status_code != httpx.codes.OK:
        return None

    try:
        return response.json()
    except ValueError as exc:
        logger.warning("Google token verification returned invalid JSON: %s", exc)
        return None
