from __future__ import annotations

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def mail_configured() -> bool:
    return bool(settings.resend_api_key and settings.mail_from)


def send_mail(to: str, subject: str, text: str, *, debug_link: str | None = None) -> bool:
    """Send a transactional email through Resend. Returns False (never raises) when it cannot be sent.

    When mail is not configured, the link is written to the log only if AUTH_DEBUG_RETURN_RESET_TOKEN is on,
    so local development works and production never logs a usable token.
    """
    if not mail_configured():
        if debug_link and settings.auth_debug_return_reset_token and not settings.is_production:
            logger.info("Mail not configured. Link for %s: %s", to, debug_link)
        else:
            logger.info("Mail not configured; email to %s was not sent", to)
        return False
    try:
        with httpx.Client(timeout=10) as client:
            resp = client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={"from": settings.mail_from, "to": [to], "subject": subject, "text": text},
            )
        if resp.status_code >= 300:
            logger.warning("Resend rejected an email: status %s", resp.status_code)
            return False
        return True
    except httpx.HTTPError as exc:
        logger.warning("Could not send email: %s", exc)
        return False
