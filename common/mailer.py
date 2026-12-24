"""Outgoing e-mail. SMTP when SMTP_HOST is set; otherwise a console backend that prints the message (development only:
a reset or verification link in a log is a credential, so outside dev the service refuses to run without SMTP)."""
import logging
import smtplib
import sys
from email.message import EmailMessage

from common.config import IS_DEV, MAIL_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_STARTTLS, SMTP_USER

log = logging.getLogger("mediassist.mail")
sent: list[dict] = []   # console backend keeps what it "sent" here (tests read it)


def check_configured() -> None:
    """Call at startup of a service that sends mail."""
    if not IS_DEV and not SMTP_HOST:
        raise RuntimeError("SMTP_HOST is not set. Outside dev the service needs a real mail server to send "
                           "password-reset and verification e-mails (set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, MAIL_FROM).")


def send_mail(to: str, subject: str, body: str) -> None:
    """Never raises: a mail problem must not change the answer the caller gives (that would reveal whether the address exists)."""
    try:
        if not SMTP_HOST:
            sent.append({"to": to, "subject": subject, "body": body})
            print(f"\n--- MAIL (console backend, dev only) ---\nTo: {to}\nSubject: {subject}\n\n{body}\n---", file=sys.stderr)
            return
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = MAIL_FROM, to, subject
        msg.set_content(body)
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as smtp:
            if SMTP_STARTTLS:
                smtp.starttls()
            if SMTP_USER:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(msg)
    except Exception:  # noqa: BLE001 - deliberately broad, see docstring
        log.exception("could not send e-mail")
