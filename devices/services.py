"""Device authentication and registration."""
import logging
from flask import current_app
from models import Device

logger = logging.getLogger("psymed.devices")


def authenticate_device(device_id: str, raw_token: str) -> Device | None:
    device = Device.query.filter_by(device_id=device_id, is_active=True).first()
    if not device:
        logger.warning("Auth failed: unknown device_id=%s", device_id)
        return None
    if not device.verify_token(raw_token):
        logger.warning("Auth failed: bad token for device_id=%s", device_id)
        return None
    return device


def get_or_create_demo_device(device_id: str, patient_id: int, raw_token: str) -> Device:
    device = Device.query.filter_by(device_id=device_id).first()
    if device:
        return device
    device = Device(
        device_id=device_id,
        patient_id=patient_id,
        api_key_hash=Device.hash_token(raw_token),
        is_active=True,
        notes="Auto-registered demo device",
    )
    from extensions import db
    db.session.add(device)
    db.session.commit()
    logger.info("Demo device auto-registered: %s", device_id)
    return device
