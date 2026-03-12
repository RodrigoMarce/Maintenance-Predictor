from datetime import datetime

from .db import db


class Log(db.Model):
    __tablename__ = "logs"

    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, index=True, nullable=False)
    machine_id = db.Column(db.String(64), index=True, nullable=False)
    temperature = db.Column(db.Float, nullable=False)
    vibration = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(32), index=True, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("timestamp", "machine_id", name="uq_logs_timestamp_machine"),
    )


class RiskAssessment(db.Model):
    __tablename__ = "risk_assessments"

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    time_window_start = db.Column(db.DateTime, nullable=True)
    time_window_end = db.Column(db.DateTime, nullable=True)
    summary_payload = db.Column(db.Text, nullable=True)
    ai_response = db.Column(db.Text, nullable=True)
    validation_status = db.Column(db.String(64), nullable=False, default="pending")
    notes = db.Column(db.Text, nullable=True)

    items = db.relationship("RiskAssessmentItem", backref="assessment", lazy=True)


class RiskAssessmentItem(db.Model):
    __tablename__ = "risk_assessment_items"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("risk_assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    machine_id = db.Column(db.String(64), nullable=False)
    risk_level = db.Column(db.String(16), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    affected_sensors = db.Column(db.Text, nullable=False)


class LlmError(db.Model):
    __tablename__ = "llm_errors"

    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("risk_assessments.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    error_type = db.Column(db.String(64), nullable=False)
    raw_response = db.Column(db.Text, nullable=True)
    details = db.Column(db.Text, nullable=True)

