"""Envoi SMTP (Gmail : mot de passe d'application). Les relances restent dans le même fil."""
import mimetypes
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

from .config import ROOT, settings


def build(profile: dict, to: str, subject: str, body: str, step: int,
          thread_ids: list[str]) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((profile.get("name", ""), settings.mail_user))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid(domain=settings.mail_user.split("@")[-1])
    if thread_ids:
        msg["In-Reply-To"] = thread_ids[-1]
        msg["References"] = " ".join(thread_ids)
    signature = (profile.get("signature") or profile.get("name", "")).strip()
    msg.set_content(f"{body.strip()}\n\n{signature}\n")

    cv = profile.get("cv_path")
    if step == 0 and cv:
        path = ROOT / cv
        if not path.exists():
            raise FileNotFoundError(f"CV introuvable : {path}")
        ctype = mimetypes.guess_type(path.name)[0] or "application/pdf"
        maintype, subtype = ctype.split("/")
        msg.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)
    return msg


def send(msg: EmailMessage) -> str:
    if not (settings.mail_user and settings.mail_password):
        raise RuntimeError("MAIL_USER / MAIL_PASSWORD manquants dans .env")
    with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ssl.create_default_context()) as s:
        s.login(settings.mail_user, settings.mail_password)
        s.send_message(msg)
    return msg["Message-ID"]
