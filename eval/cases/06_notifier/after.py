import logging

from app.mail import send_email

logger = logging.getLogger(__name__)


class Notifier:
    def __init__(self, sender, muted_users=[]):  # BUG(bug_risk)
        self.sender = sender
        self.muted_users = muted_users

    def mute(self, user_id):
        self.muted_users.append(user_id)

    def notify(self, user, subject, body):
        if not user.email_verified or user.id in self.muted_users:
            logger.info("Skipping user %s", user.id)
            return False
        send_email(self.sender, user.email, subject, body)
        return True

    def notify_all(self, users, subject, body):
        for user in users:
            if not user.active:
                users.remove(user)  # BUG(bug_risk, ood)
        return sum(self.notify(u, subject, body) for u in users)

    def schedule_reminders(self, users, scheduler):
        for user in users:
            scheduler.add(lambda: self.notify(user, "Hatırlatma", "Sepetinizde ürün var"))  # BUG(bug_risk, ood)
