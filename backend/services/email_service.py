"""SMTP email sending service.

All outbound email goes through send_email(). Set EMAIL_ENABLED=false in .env
to suppress sending during local development (messages are logged instead).
"""
import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

logger = logging.getLogger(__name__)

EMAIL_ENABLED = os.getenv("EMAIL_ENABLED", "false").lower() == "true"
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", SMTP_USERNAME)
SMTP_TLS = os.getenv("SMTP_TLS", "true").lower() == "true"


def send_email(to_addresses: List[str], subject: str, html_body: str, text_body: str = "") -> bool:
    """Send an email. Returns True on success, False on failure."""
    if not to_addresses:
        return True

    if not EMAIL_ENABLED:
        logger.info("[EMAIL DISABLED] Would send to %s | Subject: %s", to_addresses, subject)
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SMTP_FROM
        msg["To"] = ", ".join(to_addresses)

        if text_body:
            msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        if SMTP_TLS:
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
            server.ehlo()
            server.starttls()
        else:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT)

        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        server.sendmail(SMTP_FROM, to_addresses, msg.as_string())
        server.quit()

        logger.info("Email sent to %s | Subject: %s", to_addresses, subject)
        return True

    except Exception as exc:
        logger.error("Failed to send email to %s: %s", to_addresses, exc)
        return False


# ── Email templates ──────────────────────────────────────────────────────────

def _base_template(title: str, body: str) -> str:
    """Shared HTML email wrapper with CyberChange branding."""
    return f"""
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#0f172a;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td align="center" style="padding:40px 20px;">
        <table width="600" cellpadding="0" cellspacing="0"
               style="background:#1e293b;border-radius:12px;overflow:hidden;">
          <!-- Header -->
          <tr>
            <td style="background:linear-gradient(135deg,#1e40af,#0891b2);
                       padding:24px 32px;">
              <h1 style="margin:0;color:#fff;font-size:20px;">
                🔒 CyberChange Manager
              </h1>
              <p style="margin:4px 0 0;color:#bae6fd;font-size:13px;">
                Cybersecurity Change Management System
              </p>
            </td>
          </tr>
          <!-- Title -->
          <tr>
            <td style="padding:28px 32px 0;">
              <h2 style="margin:0;color:#e2e8f0;font-size:18px;">{title}</h2>
            </td>
          </tr>
          <!-- Body -->
          <tr>
            <td style="padding:16px 32px 32px;color:#94a3b8;
                       font-size:14px;line-height:1.7;">
              {body}
            </td>
          </tr>
          <!-- Footer -->
          <tr>
            <td style="background:#0f172a;padding:16px 32px;
                       color:#475569;font-size:12px;text-align:center;">
              This is an automated message from CyberChange Manager.
              Do not reply to this email.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def send_cab_review_request(
    to_emails: List[str],
    change_title: str,
    change_id: int,
    requester_name: str,
    change_type: str,
    risk_level: str,
    app_url: str = "http://localhost:8000",
) -> bool:
    subject = f"[Action Required] CAB Review: {change_title}"
    badge_color = "#dc2626" if change_type == "Emergency/Critical" else "#1e40af"
    body = f"""
    <p>Hello,</p>
    <p>A new change request has been submitted and requires your CAB review.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;
                  background:#0f172a;border-radius:8px;overflow:hidden;">
      <tr>
        <td style="padding:10px 16px;color:#64748b;width:140px;">Change ID</td>
        <td style="padding:10px 16px;color:#e2e8f0;font-weight:bold;">CR-{change_id:04d}</td>
      </tr>
      <tr style="background:#1e293b;">
        <td style="padding:10px 16px;color:#64748b;">Title</td>
        <td style="padding:10px 16px;color:#e2e8f0;">{change_title}</td>
      </tr>
      <tr>
        <td style="padding:10px 16px;color:#64748b;">Requester</td>
        <td style="padding:10px 16px;color:#e2e8f0;">{requester_name}</td>
      </tr>
      <tr style="background:#1e293b;">
        <td style="padding:10px 16px;color:#64748b;">Type</td>
        <td style="padding:10px 16px;">
          <span style="background:{badge_color};color:#fff;padding:2px 10px;
                       border-radius:99px;font-size:12px;">{change_type}</span>
        </td>
      </tr>
      <tr>
        <td style="padding:10px 16px;color:#64748b;">Risk Level</td>
        <td style="padding:10px 16px;color:#e2e8f0;">{risk_level}</td>
      </tr>
    </table>
    <p>
      <a href="{app_url}/#change/{change_id}"
         style="display:inline-block;background:#1e40af;color:#fff;
                padding:12px 24px;border-radius:8px;text-decoration:none;
                font-weight:bold;margin-top:8px;">
        Review Change Request →
      </a>
    </p>
    """
    return send_email(to_emails, subject, _base_template(f"CAB Review Required: {change_title}", body))


def send_reminder_email(
    to_emails: List[str],
    change_title: str,
    change_id: int,
    change_type: str,
    app_url: str = "http://localhost:8000",
) -> bool:
    urgency = "URGENT — Emergency change still awaiting your decision" if change_type == "Emergency/Critical" \
        else "Reminder: Change request still awaiting your review"
    subject = f"[Reminder] {urgency}: {change_title}"
    body = f"""
    <p>This is a reminder that the following change request is still pending your CAB approval:</p>
    <p style="font-size:18px;font-weight:bold;color:#e2e8f0;">CR-{change_id:04d}: {change_title}</p>
    <p>Please log in and submit your decision as soon as possible.</p>
    <p>
      <a href="{app_url}/#change/{change_id}"
         style="display:inline-block;background:#dc2626;color:#fff;
                padding:12px 24px;border-radius:8px;text-decoration:none;
                font-weight:bold;margin-top:8px;">
        Review Now →
      </a>
    </p>
    """
    return send_email(to_emails, subject, _base_template(urgency, body))


def send_decision_notification(
    to_email: str,
    requester_name: str,
    change_title: str,
    change_id: int,
    decision: str,
    reason: str = "",
    app_url: str = "http://localhost:8000",
) -> bool:
    is_approved = decision == "Approved"
    subject = f"[Change {decision}] {change_title}"
    color = "#16a34a" if is_approved else "#dc2626"
    icon = "✅" if is_approved else "❌"
    body = f"""
    <p>Hello {requester_name},</p>
    <p>Your change request <strong style="color:#e2e8f0;">CR-{change_id:04d}: {change_title}</strong>
       has been <span style="color:{color};font-weight:bold;">{icon} {decision}</span> by the CAB.</p>
    {"" if is_approved else f'<p><strong style="color:#e2e8f0;">Rejection Reason:</strong><br><span style="color:#94a3b8;">{reason}</span></p>'}
    <p>
      <a href="{app_url}/#change/{change_id}"
         style="display:inline-block;background:#1e40af;color:#fff;
                padding:12px 24px;border-radius:8px;text-decoration:none;
                font-weight:bold;margin-top:8px;">
        View Change Request →
      </a>
    </p>
    """
    return send_email([to_email], subject, _base_template(f"Change Request {decision}", body))
