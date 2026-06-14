"""SQLAlchemy models for the PsyMed Edge Server."""
import datetime
import hashlib
from flask import current_app
from extensions import db


class Device(db.Model):
    __tablename__ = "devices"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    patient_id = db.Column(db.BigInteger, nullable=False)
    api_key_hash = db.Column(db.String(128), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    firmware_version = db.Column(db.String(32), default="")
    last_seen_at = db.Column(db.DateTime, nullable=True)
    registered_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    notes = db.Column(db.Text, default="")

    readings = db.relationship("SensorReading", backref="device", lazy="dynamic")
    alerts = db.relationship("AlertEvent", backref="device", lazy="dynamic")

    @staticmethod
    def hash_token(raw_token: str) -> str:
        salt = current_app.config.get("DEVICE_TOKEN_SALT", "dev-salt")
        return hashlib.sha256(f"{salt}{raw_token}".encode()).hexdigest()

    def verify_token(self, raw_token: str) -> bool:
        return self.api_key_hash == self.hash_token(raw_token)

    def touch(self, firmware_version: str = ""):
        self.last_seen_at = datetime.datetime.utcnow()
        if firmware_version:
            self.firmware_version = firmware_version

    @property
    def is_online(self) -> bool:
        if self.last_seen_at is None:
            return False
        timeout = current_app.config.get("DISCONNECT_TIMEOUT_SECONDS", 90)
        delta = (datetime.datetime.utcnow() - self.last_seen_at).total_seconds()
        return delta <= timeout


class SensorReading(db.Model):
    __tablename__ = "sensor_readings"

    id = db.Column(db.Integer, primary_key=True)
    device_id_fk = db.Column(db.Integer, db.ForeignKey("devices.id"), nullable=False)
    patient_id = db.Column(db.BigInteger, nullable=False, index=True)

    temperature_c = db.Column(db.Float, nullable=True)
    humidity_percent = db.Column(db.Float, nullable=True)
    pulse_raw = db.Column(db.Integer, nullable=True)
    heart_rate_bpm = db.Column(db.Integer, nullable=True)

    local_alarm_active = db.Column(db.Boolean, default=False)
    wifi_rssi = db.Column(db.Integer, nullable=True)
    battery_percent = db.Column(db.Float, nullable=True)
    uptime_ms = db.Column(db.BigInteger, nullable=True)
    firmware_version = db.Column(db.String(32), default="")

    recorded_at = db.Column(db.DateTime, nullable=True)
    received_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, index=True)


class AlertEvent(db.Model):
    __tablename__ = "alert_events"

    HIGH_HEART_RATE = "HIGH_HEART_RATE"
    LOW_HEART_RATE = "LOW_HEART_RATE"
    HIGH_TEMPERATURE = "HIGH_TEMPERATURE"
    HIGH_STRESS_LEVEL = "HIGH_STRESS_LEVEL"
    DEVICE_DISCONNECTED = "DEVICE_DISCONNECTED"
    SENSOR_ERROR = "SENSOR_ERROR"

    id = db.Column(db.Integer, primary_key=True)
    device_id_fk = db.Column(db.Integer, db.ForeignKey("devices.id"), nullable=False)
    patient_id = db.Column(db.BigInteger, nullable=False, index=True)

    alert_type = db.Column(db.String(32), nullable=False)
    severity = db.Column(db.String(16), nullable=False)
    message = db.Column(db.Text, nullable=False)

    trigger_bpm = db.Column(db.Integer, nullable=True)
    trigger_temperature = db.Column(db.Float, nullable=True)
    trigger_humidity = db.Column(db.Float, nullable=True)
    trigger_pulse_raw = db.Column(db.Integer, nullable=True)

    detected_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    synced_at = db.Column(db.DateTime, nullable=True)
    sync_status = db.Column(db.String(16), default="pending")

    @property
    def edge_event_id(self) -> str:
        return f"edge-alert-{self.id}"


class DailySummary(db.Model):
    __tablename__ = "daily_summaries"

    NORMAL = "normal"
    WATCH = "watch"
    CRITICAL = "critical"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.BigInteger, nullable=False, index=True)
    date = db.Column(db.Date, nullable=False)

    total_readings = db.Column(db.Integer, default=0)
    valid_readings = db.Column(db.Integer, default=0)
    avg_heart_rate = db.Column(db.Float, nullable=True)
    min_heart_rate = db.Column(db.Integer, nullable=True)
    max_heart_rate = db.Column(db.Integer, nullable=True)
    avg_temperature = db.Column(db.Float, nullable=True)
    min_temperature = db.Column(db.Float, nullable=True)
    max_temperature = db.Column(db.Float, nullable=True)
    stress_event_count = db.Column(db.Integer, default=0)
    alert_count = db.Column(db.Integer, default=0)
    disconnected_minutes = db.Column(db.Integer, default=0)
    risk_level = db.Column(db.String(16), default=NORMAL)
    summary_text = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    synced_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (db.UniqueConstraint("patient_id", "date"),)

    @property
    def edge_summary_id(self) -> str:
        return f"edge-summary-{self.date}-{self.patient_id}"


class SyncBuffer(db.Model):
    __tablename__ = "sync_buffer"

    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"

    BACKOFF = [60, 300, 900, 3600]

    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(32), nullable=False)
    entity_id = db.Column(db.String(64), nullable=False)
    payload = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(16), default=PENDING)
    attempt_count = db.Column(db.Integer, default=0)
    last_error = db.Column(db.Text, default="")
    next_retry_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    synced_at = db.Column(db.DateTime, nullable=True)

    def mark_synced(self):
        self.status = self.SYNCED
        self.synced_at = datetime.datetime.utcnow()

    def mark_failed(self, error: str, max_attempts: int):
        self.attempt_count += 1
        self.last_error = error[:1000]
        idx = min(self.attempt_count - 1, len(self.BACKOFF) - 1)
        self.next_retry_at = datetime.datetime.utcnow() + datetime.timedelta(seconds=self.BACKOFF[idx])
        if self.attempt_count >= max_attempts:
            self.status = self.FAILED
