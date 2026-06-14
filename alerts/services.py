"""Alert detection with sliding window rules."""
import logging
from extensions import db
from models import AlertEvent, SensorReading
from sync.services import enqueue_alert

logger = logging.getLogger("psymed.alerts")

WINDOW = 3
HIGH_BPM_THRESHOLD = 110
LOW_BPM_THRESHOLD = 50
HIGH_TEMP_THRESHOLD = 38.0
STRESS_BPM_THRESHOLD = 95


class AlertDetectionService:
    def __init__(self, device):
        self.device = device

    def _recent_readings(self) -> list[SensorReading]:
        return (
            SensorReading.query.filter_by(device_id_fk=self.device.id)
            .order_by(SensorReading.received_at.desc())
            .limit(WINDOW)
            .all()
        )

    def evaluate(self, current_reading: SensorReading) -> list[AlertEvent]:
        recent = self._recent_readings()
        alerts = []
        alerts += self._check_high_heart_rate(recent)
        alerts += self._check_low_heart_rate(recent)
        alerts += self._check_high_temperature(current_reading)
        alerts += self._check_stress_level(recent)
        alerts += self._check_sensor_error(current_reading)

        for alert in alerts:
            enqueue_alert(alert)
        return alerts

    def _check_high_heart_rate(self, recent: list) -> list[AlertEvent]:
        eligible = [r for r in recent if r.heart_rate_bpm is not None]
        if len(eligible) < WINDOW:
            return []
        if all(r.heart_rate_bpm >= HIGH_BPM_THRESHOLD for r in eligible):
            return [self._create_alert(
                AlertEvent.HIGH_HEART_RATE, "high",
                f"Heart rate >= {HIGH_BPM_THRESHOLD} bpm in {WINDOW} consecutive readings.",
                eligible[0],
            )]
        return []

    def _check_low_heart_rate(self, recent: list) -> list[AlertEvent]:
        eligible = [r for r in recent if r.heart_rate_bpm is not None]
        if len(eligible) < WINDOW:
            return []
        if all(r.heart_rate_bpm <= LOW_BPM_THRESHOLD for r in eligible):
            return [self._create_alert(
                AlertEvent.LOW_HEART_RATE, "medium",
                f"Heart rate <= {LOW_BPM_THRESHOLD} bpm in {WINDOW} consecutive readings.",
                eligible[0],
            )]
        return []

    def _check_high_temperature(self, reading: SensorReading) -> list[AlertEvent]:
        if reading.temperature_c and reading.temperature_c >= HIGH_TEMP_THRESHOLD:
            return [self._create_alert(
                AlertEvent.HIGH_TEMPERATURE, "high",
                f"Temperature {reading.temperature_c:.1f} °C exceeds {HIGH_TEMP_THRESHOLD} °C.",
                reading,
            )]
        return []

    def _check_stress_level(self, recent: list) -> list[AlertEvent]:
        stress_hits = sum(
            1 for r in recent
            if (r.heart_rate_bpm or 0) >= STRESS_BPM_THRESHOLD and r.local_alarm_active
        )
        if stress_hits >= 2:
            return [self._create_alert(
                AlertEvent.HIGH_STRESS_LEVEL, "medium",
                f"Stress indicators in {stress_hits} of last {WINDOW} readings.",
                recent[0] if recent else None,
            )]
        return []

    def _check_sensor_error(self, reading: SensorReading) -> list[AlertEvent]:
        if (
            reading.temperature_c is None
            and reading.humidity_percent is None
            and reading.pulse_raw is None
        ):
            return [self._create_alert(
                AlertEvent.SENSOR_ERROR, "low",
                "All physiological sensor values are None. Possible sensor failure.",
                reading,
            )]
        return []

    def _create_alert(self, alert_type, severity, message, reading) -> AlertEvent:
        alert = AlertEvent(
            device_id_fk=self.device.id,
            patient_id=self.device.patient_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            trigger_bpm=reading.heart_rate_bpm if reading else None,
            trigger_temperature=reading.temperature_c if reading else None,
            trigger_humidity=reading.humidity_percent if reading else None,
            trigger_pulse_raw=reading.pulse_raw if reading else None,
        )
        db.session.add(alert)
        db.session.flush()
        logger.warning("Alert created: type=%s severity=%s device=%s", alert_type, severity, self.device.device_id)
        return alert
