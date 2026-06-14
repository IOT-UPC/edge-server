"""HTTP client for Central Backend sync."""
import logging
import requests
from flask import current_app

logger = logging.getLogger("psymed.sync")

TIMEOUT = 10


def _headers() -> dict:
    token = current_app.config.get("CENTRAL_BACKEND_SERVICE_TOKEN", "")
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }


def post_alert(payload: dict) -> bool:
    url = f"{current_app.config['CENTRAL_BACKEND_URL']}/api/iot/alerts"
    try:
        resp = requests.post(url, json=payload, headers=_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        logger.info("Alert synced to backend: %s", payload.get("edge_event_id"))
        return True
    except Exception as exc:
        logger.error("Failed to sync alert: %s", exc)
        return False


def post_daily_summary(payload: dict) -> bool:
    url = f"{current_app.config['CENTRAL_BACKEND_URL']}/api/iot/daily-summary"
    try:
        resp = requests.post(url, json=payload, headers=_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        logger.info("Daily summary synced: %s", payload.get("edge_summary_id"))
        return True
    except Exception as exc:
        logger.error("Failed to sync summary: %s", exc)
        return False


def post_device_status(payload: dict) -> bool:
    url = f"{current_app.config['CENTRAL_BACKEND_URL']}/api/iot/device-status"
    try:
        resp = requests.post(url, json=payload, headers=_headers(), timeout=TIMEOUT)
        resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Failed to sync device status: %s", exc)
        return False
