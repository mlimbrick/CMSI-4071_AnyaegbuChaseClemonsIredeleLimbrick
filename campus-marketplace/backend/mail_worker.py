"""Queue upcoming reminders and deliver due appointment emails in one scheduled run."""

import logging
from datetime import timedelta

from main import Booking, EmailJob, SessionLocal, User, appointment_email, utc_now
from sqlalchemy import select, update
from verification_mail import send_mail

logger = logging.getLogger(__name__)


def queue_reminders():
    with SessionLocal.begin() as db:
        now = utc_now()
        bookings = db.scalars(
            select(Booking).where(
                Booking.status == "confirmed",
                Booking.reminder_queued.is_(False),
                Booking.starts_at > now,
                Booking.starts_at <= now + timedelta(hours=24),
            )
        ).all()
        for booking in bookings:
            result = db.execute(
                update(Booking)
                .where(
                    Booking.id == booking.id,
                    Booking.status == "confirmed",
                    Booking.reminder_queued.is_(False),
                    Booking.starts_at == booking.starts_at,
                )
                .values(reminder_queued=True)
            )
            if result.rowcount:
                for user_id in (booking.vendor_id, booking.customer_id):
                    appointment_email(
                        db,
                        db.get(User, user_id),
                        booking,
                        "Appointment reminder",
                        reminder=True,
                    )


def deliver_due(transport=send_mail):
    with SessionLocal() as db:
        ids = list(
            db.scalars(
                select(EmailJob.id)
                .where(
                    EmailJob.next_attempt <= utc_now(),
                    EmailJob.attempts < 6,
                )
                .order_by(EmailJob.id)
                .limit(100)
            )
        )
    failures = 0
    for job_id in ids:
        with SessionLocal() as db:
            now = utc_now()
            result = db.execute(
                update(EmailJob)
                .where(
                    EmailJob.id == job_id,
                    EmailJob.next_attempt <= now,
                    EmailJob.attempts < 6,
                )
                .values(
                    attempts=EmailJob.attempts + 1,
                    next_attempt=now + timedelta(minutes=10),
                )
            )
            db.commit()
            if not result.rowcount:
                continue
            job = db.get(EmailJob, job_id)
            if job.booking_id is not None:
                booking = db.get(Booking, job.booking_id)
                if (
                    not booking
                    or booking.status != "confirmed"
                    or booking.starts_at != job.reminder_for
                    or booking.starts_at <= utc_now()
                ):
                    db.delete(job)
                    db.commit()
                    continue
            try:
                transport(job.address, job.subject, job.message)
            except (OSError, ValueError, KeyError) as error:
                failures += 1
                logger.warning(
                    "Mail job %s attempt %s failed (%s)",
                    job.id,
                    job.attempts,
                    type(error).__name__,
                )
                continue
            db.delete(job)
            db.commit()
    return failures


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    queue_reminders()
    raise SystemExit(1 if deliver_due() else 0)
