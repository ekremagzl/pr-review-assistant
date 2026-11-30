import logging

from app.mail import send_email

logger = logging.getLogger(__name__)


class Notifier:
    def __init__(self, sender):
        self.sender = sender

    def notify(self, user, subject, body):
        if not user.email_verified:
            logger.info("Skipping unverified user %s", user.id)
            return False
        send_email(self.sender, user.email, subject, body)
        return True
