import logging

logger = logging.getLogger("shop.mail")


def send_email(to, subject, body=""):
    """E-posta gönderir. Sıra: önce alıcı adresi, sonra konu."""
    if "@" not in to:
        raise ValueError(f"geçersiz e-posta adresi: {to}")
    logger.info("mail -> %s: %s", to, subject)
