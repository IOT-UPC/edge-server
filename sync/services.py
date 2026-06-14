"""Backend sync service with retry buffer."""
import datetime
import logging
from flask import current_app
from extensions import db
from models import SyncBuffer
from sync import clients

logger = logging.getLogger("psymed.sync")


def enqueue_alert(alert) -> SyncBuffer:
    payload = {
        "edge_event_id": alert.edge_event_id,
        "device_id": alert.device.device_id,
        "patient_id": alert.patient_id,
        "type": alert.alert_type,
        "severity": alert.severity,
        "message": alert.message,
        "detected_at": alert.detected_at.isoformat() if alert.detected_at else datetime.datetime.utcnow().isoformat(),
        "metrics": {
            "heart_rate_bpm": alert.trigger_bpm,
            "temperature_c": alert.trigger_temperature,
            "humidity_percent": alert.trigger_humidity,
        },
    }

    item = SyncBuffer(
        entity_type="alert",
        entity_id=alert.edge_event_id,
        payload=payload,
    )
    db.session.add(item)
    db.session.flush()

    if clients.post_alert(payload):
        item.mark_synced()
        alert.synced_at = datetime.datetime.utcnow()
        alert.sync_status = "synced"
    else:
        item.mark_failed("Immediate delivery failed", current_app.config["SYNC_RETRY_MAX_ATTEMPTS"])

    db.session.commit()
    return item


def enqueue_daily_summary(summary) -> SyncBuffer:
    payload = {
        "edge_summary_id": summary.edge_summary_id,
        "patient_id": summary.patient_id,
        "date": str(summary.date),
        "risk_level": summary.risk_level,
        "summary_text": summary.summary_text,
        "metrics": {
            "total_readings": summary.total_readings,
            "valid_readings": summary.valid_readings,
            "avg_heart_rate": summary.avg_heart_rate,
            "max_heart_rate": summary.max_heart_rate,
            "avg_temperature_c": summary.avg_temperature,
            "alert_count": summary.alert_count,
            "disconnected_minutes": summary.disconnected_minutes,
        },
    }

    item = SyncBuffer(
        entity_type="daily_summary",
        entity_id=summary.edge_summary_id,
        payload=payload,
    )
    db.session.add(item)
    db.session.flush()

    if clients.post_daily_summary(payload):
        item.mark_synced()
        summary.synced_at = datetime.datetime.utcnow()
    else:
        item.mark_failed("Immediate delivery failed", current_app.config["SYNC_RETRY_MAX_ATTEMPTS"])

    db.session.commit()
    return item


def process_pending() -> dict:
    max_attempts = current_app.config["SYNC_RETRY_MAX_ATTEMPTS"]
    now = datetime.datetime.utcnow()
    pending = SyncBuffer.query.filter(
        SyncBuffer.status == SyncBuffer.PENDING,
        SyncBuffer.next_retry_at <= now,
    ).all()

    results = {"processed": 0, "succeeded": 0, "failed": 0}
    for item in pending:
        results["processed"] += 1
        success = False

        if item.entity_type == "alert":
            success = clients.post_alert(item.payload)
        elif item.entity_type == "daily_summary":
            success = clients.post_daily_summary(item.payload)
        elif item.entity_type == "device_status":
            success = clients.post_device_status(item.payload)

        if success:
            item.mark_synced()
            results["succeeded"] += 1
        else:
            item.mark_failed("Retry failed", max_attempts)
            results["failed"] += 1

    db.session.commit()
    logger.info("Sync retry: %s", results)
    return results
