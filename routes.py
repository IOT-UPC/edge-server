"""Flask blueprints for PsyMed Edge Server API."""
import datetime
from flask import Blueprint, jsonify, request, current_app
from extensions import db
from models import Device
from devices.services import authenticate_device, get_or_create_demo_device
from readings.services import ingest_reading
from alerts.services import AlertDetectionService
from sync.services import process_pending

iot_bp = Blueprint("iot", __name__, url_prefix="/api/iot")
sync_bp = Blueprint("sync", __name__, url_prefix="/api/sync")
health_bp = Blueprint("health", __name__, url_prefix="/api")


@iot_bp.route("/readings", methods=["POST"])
def ingest():
    raw_token = request.headers.get("X-Device-Token", "")
    if not raw_token:
        return jsonify({"error": "Missing X-Device-Token header"}), 401

    data = request.get_json(silent=True)
    if not data or "device_id" not in data:
        return jsonify({"error": "Invalid payload"}), 400

    device_id = data["device_id"]
    patient_id = data.get("patient_id")
    device = authenticate_device(device_id, raw_token)

    if device is None and current_app.config.get("DEBUG") and patient_id:
        device = get_or_create_demo_device(device_id, patient_id, raw_token)
    elif device is None:
        return jsonify({"error": "Unauthorized"}), 401

    reading = ingest_reading(device, data)
    alert_generated = False
    if reading is not None:
        alerts = AlertDetectionService(device).evaluate(reading)
        alert_generated = len(alerts) > 0

    return jsonify({
        "status": "accepted",
        "reading_id": f"edge-read-{reading.id if reading else 'rate-limited'}",
        "alert_generated": alert_generated,
        "server_time": datetime.datetime.utcnow().isoformat() + "Z",
    }), 201


@iot_bp.route("/devices/<device_id>/status", methods=["GET"])
def device_status(device_id: str):
    device = Device.query.filter_by(device_id=device_id).first()
    if not device:
        return jsonify({"error": "Device not found"}), 404
    return jsonify({
        "device_id": device.device_id,
        "patient_id": device.patient_id,
        "is_active": device.is_active,
        "firmware_version": device.firmware_version,
        "last_seen_at": device.last_seen_at.isoformat() if device.last_seen_at else None,
        "registered_at": device.registered_at.isoformat() if device.registered_at else None,
        "is_online": device.is_online,
    })


@sync_bp.route("/retry", methods=["POST"])
def retry():
    results = process_pending()
    return jsonify({"status": "done", "results": results})


@health_bp.route("/health", methods=["GET"])
def health():
    from models import SensorReading
    try:
        device_count = Device.query.filter_by(is_active=True).count()
        reading_count = SensorReading.query.count()
        online_count = sum(1 for d in Device.query.filter_by(is_active=True).all() if d.is_online)
        return jsonify({
            "status": "ok",
            "server_time": datetime.datetime.utcnow().isoformat() + "Z",
            "active_devices": device_count,
            "online_devices": online_count,
            "total_readings": reading_count,
        })
    except Exception as exc:
        return jsonify({"status": "error", "detail": str(exc)}), 500
