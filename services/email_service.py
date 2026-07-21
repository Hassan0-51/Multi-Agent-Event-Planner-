import base64
import os
import smtplib
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import List, Optional

from googleapiclient.discovery import build

from services.google_auth import get_credentials, is_authenticated


def _valid_emails(recipients: List[str]) -> List[str]:
    return [r.strip() for r in recipients if r and "@" in r]


def _send_via_smtp(to: List[str], subject: str, body: str, attachments: Optional[List[str]] = None) -> dict:
    smtp_user = os.getenv("GMAIL_USER") or os.getenv("SMTP_USER")
    smtp_pass = os.getenv("GMAIL_APP_PASSWORD") or os.getenv("SMTP_PASSWORD")
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    if not smtp_user or not smtp_pass:
        return {"sent": False, "error": "SMTP not configured. Set GMAIL_USER and GMAIL_APP_PASSWORD in .env"}

    msg = MIMEMultipart()
    msg["From"] = smtp_user
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    for path in attachments or []:
        if not path or not os.path.exists(path):
            continue
        part = MIMEBase("application", "octet-stream")
        part.set_payload(Path(path).read_bytes())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f'attachment; filename="{Path(path).name}"')
        msg.attach(part)

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_user, to, msg.as_string())

    return {"sent": True, "method": "smtp", "recipients": to}


def _send_via_gmail_api(to: List[str], subject: str, body: str, attachments: Optional[List[str]] = None) -> dict:
    creds = get_credentials()
    if not creds:
        return {"sent": False, "error": "Google account not connected. Visit /api/google/auth"}

    service = build("gmail", "v1", credentials=creds)
    msg = MIMEMultipart()
    msg["To"] = ", ".join(to)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    for path in attachments or []:
        if not path or not os.path.exists(path):
            continue
        part = MIMEBase("application", "octet-stream")
        part.set_payload(Path(path).read_bytes())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f'attachment; filename="{Path(path).name}"')
        msg.attach(part)

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    result = service.users().messages().send(userId="me", body={"raw": raw}).execute()
    return {"sent": True, "method": "gmail_api", "message_id": result.get("id"), "recipients": to}


def send_email(to: List[str], subject: str, body: str, attachments: Optional[List[str]] = None) -> dict:
    recipients = _valid_emails(to)
    if not recipients:
        return {"sent": False, "error": "No valid email addresses provided"}

    if is_authenticated():
        try:
            return _send_via_gmail_api(recipients, subject, body, attachments)
        except Exception as exc:
            smtp_result = _send_via_smtp(recipients, subject, body, attachments)
            if smtp_result.get("sent"):
                return smtp_result
            return {"sent": False, "error": f"Gmail API failed: {exc}"}

    smtp_result = _send_via_smtp(recipients, subject, body, attachments)
    if smtp_result.get("sent"):
        return smtp_result

    return {
        "sent": False,
        "error": "Email not sent. Connect Google at /api/google/auth or set GMAIL_USER + GMAIL_APP_PASSWORD.",
    }
