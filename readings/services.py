"""Reading ingestion service."""
import datetime
import logging
from flask import current_app
from extensions import db
from models import Device, SensorReading

logger = logging.getLogger("psymed.readings")


def _parse_timestamp(value) -> datetime.datetime | None:
    if not value:
        return None
    if isinstance(value, datetime.datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return None
    return None


def ingest_reading(device: Device, data: dict) -> SensorReading | None:
    readings_data = data.get("readings") or {}
    device_status = data.get("device_status") or {}
    firmware_version = data.get("firmware_version", "")

    rate_limit = current_app.config.get("READING_RATE_LIMIT_SECONDS", 5)
    if device.last_seen_at:
        elapsed = (datetime.datetime.utcnow() - device.last_seen_at).total_seconds()
        if elapsed < rate_limit:
            logger.debug("Rate-limit hit for device %s (%.1fs ago)", device.device_id, elapsed)
            return None

    reading = SensorReading(
        device_id_fk=device.id,
        patient_id=device.patient_id,
        temperature_c=readings_data.get("temperature_c"),
        humidity_percent=readings_data.get("humidity_percent"),
        pulse_raw=readings_data.get("pulse_raw"),
        heart_rate_bpm=readings_data.get("heart_rate_bpm"),
        local_alarm_active=device_status.get("local_alarm_active", False),
        wifi_rssi=device_status.get("wifi_rssi"),
        battery_percent=device_status.get("battery_percent"),
        uptime_ms=data.get("uptime_ms"),
        firmware_version=firmware_version,
        recorded_at=_parse_timestamp(data.get("timestamp")),
    )
    db.session.add(reading)
    device.touch(firmware_version=firmware_version)
    db.session.commit()

    logger.info("Reading %d saved for device %s", reading.id, device.device_id)
    return reading
