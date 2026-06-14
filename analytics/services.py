"""Daily summary generation."""
import datetime
import logging
from flask import current_app
from sqlalchemy import func
from extensions import db
from models import AlertEvent, DailySummary, SensorReading
from sync.services import enqueue_daily_summary

logger = logging.getLogger("psymed.analytics")


class DailySummaryService:
    def generate_for_date(self, target_date: datetime.date) -> list[DailySummary]:
        patient_ids = (
            db.session.query(SensorReading.patient_id)
            .filter(func.date(SensorReading.received_at) == target_date)
            .distinct()
            .all()
        )

        results = []
        for (patient_id,) in patient_ids:
            summary = self._build_summary(patient_id, target_date)
            results.append(summary)
            enqueue_daily_summary(summary)
        return results

    def _build_summary(self, patient_id: int, date: datetime.date) -> DailySummary:
        readings = SensorReading.query.filter(
            SensorReading.patient_id == patient_id,
            func.date(SensorReading.received_at) == date,
        )
        total = readings.count()
        valid = readings.filter(
            db.or_(SensorReading.temperature_c.isnot(None), SensorReading.pulse_raw.isnot(None))
        ).count()

        bpm_q = readings.filter(SensorReading.heart_rate_bpm.isnot(None))
        bpm_stats = {
            "avg": db.session.query(func.avg(SensorReading.heart_rate_bpm)).filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
                SensorReading.heart_rate_bpm.isnot(None),
            ).scalar(),
            "min": db.session.query(func.min(SensorReading.heart_rate_bpm)).filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
                SensorReading.heart_rate_bpm.isnot(None),
            ).scalar(),
            "max": db.session.query(func.max(SensorReading.heart_rate_bpm)).filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
                SensorReading.heart_rate_bpm.isnot(None),
            ).scalar(),
        }

        temp_stats = {
            "avg": db.session.query(func.avg(SensorReading.temperature_c)).filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
                SensorReading.temperature_c.isnot(None),
            ).scalar(),
            "min": db.session.query(func.min(SensorReading.temperature_c)).filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
                SensorReading.temperature_c.isnot(None),
            ).scalar(),
            "max": db.session.query(func.max(SensorReading.temperature_c)).filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
                SensorReading.temperature_c.isnot(None),
            ).scalar(),
        }

        alerts = AlertEvent.query.filter(
            AlertEvent.patient_id == patient_id,
            func.date(AlertEvent.detected_at) == date,
        )
        alert_count = alerts.count()
        stress_count = alerts.filter_by(alert_type=AlertEvent.HIGH_STRESS_LEVEL).count()
        disconnected_minutes = self._estimate_disconnected_minutes(patient_id, date)
        risk_level = self._compute_risk(alert_count, bpm_stats["max"])
        summary_text = self._generate_text(alert_count, bpm_stats, temp_stats, disconnected_minutes)

        summary = DailySummary.query.filter_by(patient_id=patient_id, date=date).first()
        if not summary:
            summary = DailySummary(patient_id=patient_id, date=date)
            db.session.add(summary)

        summary.total_readings = total
        summary.valid_readings = valid
        summary.avg_heart_rate = bpm_stats["avg"]
        summary.min_heart_rate = int(bpm_stats["min"]) if bpm_stats["min"] is not None else None
        summary.max_heart_rate = int(bpm_stats["max"]) if bpm_stats["max"] is not None else None
        summary.avg_temperature = temp_stats["avg"]
        summary.min_temperature = temp_stats["min"]
        summary.max_temperature = temp_stats["max"]
        summary.stress_event_count = stress_count
        summary.alert_count = alert_count
        summary.disconnected_minutes = disconnected_minutes
        summary.risk_level = risk_level
        summary.summary_text = summary_text

        db.session.commit()
        logger.info("Summary generated: patient=%d date=%s risk=%s", patient_id, date, risk_level)
        return summary

    def _estimate_disconnected_minutes(self, patient_id: int, date: datetime.date) -> int:
        timeout = current_app.config.get("DISCONNECT_TIMEOUT_SECONDS", 90)
        timestamps = [
            r.received_at
            for r in SensorReading.query.filter(
                SensorReading.patient_id == patient_id,
                func.date(SensorReading.received_at) == date,
            ).order_by(SensorReading.received_at.asc()).all()
        ]

        disconnected_seconds = 0
        for i in range(1, len(timestamps)):
            gap = (timestamps[i] - timestamps[i - 1]).total_seconds()
            if gap > timeout:
                disconnected_seconds += gap - timeout
        return int(disconnected_seconds / 60)

    @staticmethod
    def _compute_risk(alert_count: int, max_bpm) -> str:
        if alert_count >= 3 or (max_bpm and max_bpm >= 120):
            return DailySummary.CRITICAL
        if alert_count >= 1 or (max_bpm and max_bpm >= 110):
            return DailySummary.WATCH
        return DailySummary.NORMAL

    @staticmethod
    def _generate_text(alert_count, bpm_stats, temp_stats, disc_min) -> str:
        parts = []
        if alert_count > 0:
            parts.append(f"Se detectaron {alert_count} alertas durante el día.")
        if bpm_stats.get("max") and bpm_stats["max"] >= 110:
            parts.append(f"Frecuencia cardíaca máxima: {int(bpm_stats['max'])} lpm.")
        if temp_stats.get("max") and temp_stats["max"] >= 38.0:
            parts.append(f"Temperatura máxima: {temp_stats['max']:.1f} °C.")
        if disc_min > 5:
            parts.append(f"Desconexión estimada: {disc_min} minutos.")
        return " ".join(parts) if parts else "Día sin incidencias registradas."
