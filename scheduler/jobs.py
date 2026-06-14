"""Scheduled jobs for the PsyMed Edge Server (Flask)."""
import datetime
import logging
from flask import current_app
from extensions import db
from models import AlertEvent, Device, SensorReading
from sync.services import enqueue_alert, process_pending
from analytics.services import DailySummaryService

logger = logging.getLogger("psymed.scheduler")


def detect_disconnected_devices():
    timeout = current_app.config.get("DISCONNECT_TIMEOUT_SECONDS", 90)
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(seconds=timeout)

    offline_devices = Device.query.filter(
        Device.is_active.is_(True),
        Device.last_seen_at < cutoff,
    ).all()

    for device in offline_devices:
        recent = AlertEvent.query.filter(
            AlertEvent.device_id_fk == device.id,
            AlertEvent.alert_type == AlertEvent.DEVICE_DISCONNECTED,
            AlertEvent.detected_at >= datetime.datetime.utcnow() - datetime.timedelta(minutes=5),
        ).first()

        if not recent:
            alert = AlertEvent(
                device_id_fk=device.id,
                patient_id=device.patient_id,
                alert_type=AlertEvent.DEVICE_DISCONNECTED,
                severity="medium",
                message=f"No reading received in {timeout}s. Device may be offline.",
            )
            db.session.add(alert)
            db.session.flush()
            enqueue_alert(alert)
            logger.warning("Device disconnected: %s", device.device_id)


def retry_sync():
    results = process_pending()
    logger.info("Sync retry results: %s", results)
    return results


def generate_daily_summaries(target_date: datetime.date | None = None):
    if target_date is None:
        target_date = (datetime.datetime.utcnow() - datetime.timedelta(days=1)).date()
    service = DailySummaryService()
    summaries = service.generate_for_date(target_date)
    logger.info("Generated %d summaries for %s", len(summaries), target_date)
    return summaries


def clean_old_readings():
    retention_days = current_app.config.get("READING_RETENTION_DAYS", 30)
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(days=retention_days)
    deleted = SensorReading.query.filter(SensorReading.received_at < cutoff).delete()
    db.session.commit()
    logger.info("Cleaned %d old readings (older than %d days)", deleted, retention_days)
    return deleted
