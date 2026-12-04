import smtplib
from email.message import EmailMessage

SMTP_HOST = "localhost"


def send_email(to, subject, body):
    msg = EmailMessage()
    msg["To"], msg["Subject"], msg["From"] = to, subject, "kutuphane@example.com"
    msg.set_content(body)
    with smtplib.SMTP(SMTP_HOST, timeout=10) as smtp:
        smtp.send_message(msg)
