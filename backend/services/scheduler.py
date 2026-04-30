"""APScheduler background job that sends reminder emails for pending changes.

Schedule:
  - Emergency/Critical changes: reminder every 5 hours to undecided CAB members
  - Standard changes:           reminder every 5 days  to undecided CAB members
  - Reminders stop once every assigned CAB member has voted
"""
import logging
import os
from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

APP_URL = os.getenv("APP_URL", "http://localhost:8000")

# Reminder intervals
EMERGENCY_HOURS = 5
STANDARD_DAYS = 5

_scheduler: BackgroundScheduler | None = None


def _send_reminders():
    """Check all pending changes and send reminder emails where due."""
    # Import here to avoid circular imports at module load time
    from database import SessionLocal
    from models import ChangeRequest, CABAssignment, Approval
    from services.email_service import send_reminder_email

    db: Session = SessionLocal()
    try:
        now = datetime.utcnow()

        # Fetch all changes still awaiting approval
        pending = db.query(ChangeRequest).filter(
            ChangeRequest.status == "Pending Approval"
        ).all()

        for change in pending:
            # Determine whether a reminder is due
            if change.change_type == "Emergency/Critical":
                threshold = timedelta(hours=EMERGENCY_HOURS)
            else:
                threshold = timedelta(days=STANDARD_DAYS)

            last_sent = change.last_reminder_sent or change.updated_at
            if (now - last_sent) < threshold:
                continue  # Not yet time to remind

            # Collect CAB members who have NOT yet voted
            voted_ids = {a.user_id for a in db.query(Approval)
                         .filter(Approval.change_request_id == change.id).all()}

            undecided = [
                a.user for a in db.query(CABAssignment)
                .filter(CABAssignment.change_request_id == change.id).all()
                if a.user_id not in voted_ids
            ]

            if not undecided:
                continue  # All have voted — nothing to remind

            emails = [u.email for u in undecided if u.is_active]
            if not emails:
                continue

            logger.info(
                "Sending reminder for CR-%04d (%s) to %d member(s)",
                change.id, change.change_type, len(emails),
            )

            success = send_reminder_email(
                to_emails=emails,
                change_title=change.title,
                change_id=change.id,
                change_type=change.change_type,
                app_url=APP_URL,
            )

            if success:
                change.last_reminder_sent = now
                db.commit()

    except Exception as exc:
        logger.error("Reminder job failed: %s", exc)
        db.rollback()
    finally:
        db.close()


def start_scheduler():
    """Start the APScheduler background scheduler (call once at app startup)."""
    global _scheduler

    _scheduler = BackgroundScheduler(daemon=True)

    # Run every hour — the job itself decides whether a reminder is actually due
    _scheduler.add_job(
        _send_reminders,
        trigger="interval",
        hours=1,
        id="reminder_job",
        replace_existing=True,
        misfire_grace_time=300,  # tolerate up to 5 min delay before skipping
    )

    _scheduler.start()
    logger.info("Email reminder scheduler started (checks every hour)")


def stop_scheduler():
    """Gracefully stop the scheduler (call at app shutdown)."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
