from flask import Blueprint, jsonify, request

from .models import RiskAssessment, RiskAssessmentItem
from .services_risk_analysis import run_risk_assessment

ai_bp = Blueprint("ai", __name__)


@ai_bp.post("/analyze")
def analyze():
    # Use all historical logs; request body is ignored for now.
    _ = request.get_json(silent=True)

    try:
        assessment, items = run_risk_assessment()
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001
        # Generic error path
        return jsonify({"error": "Failed to run analysis", "details": str(exc)}), 500

    return jsonify(_serialize_assessment_with_items(assessment, items)), 200


@ai_bp.get("/latest")
def latest():
    assessment = (
        RiskAssessment.query.order_by(RiskAssessment.created_at.desc())
        .filter(RiskAssessment.validation_status != "pending")
        .first()
    )
    if not assessment:
        return jsonify({"error": "No assessments found"}), 404

    items = RiskAssessmentItem.query.filter_by(assessment_id=assessment.id).all()
    return jsonify(_serialize_assessment_with_items(assessment, items)), 200


def _serialize_assessment_with_items(assessment, items):
    return {
        "id": assessment.id,
        "created_at": assessment.created_at.isoformat() if assessment.created_at else None,
        "time_window_start": assessment.time_window_start.isoformat()
        if assessment.time_window_start
        else None,
        "time_window_end": assessment.time_window_end.isoformat()
        if assessment.time_window_end
        else None,
        "validation_status": assessment.validation_status,
        "notes": assessment.notes,
        "items": [
            {
                "id": item.id,
                "machine_id": item.machine_id,
                "risk_level": item.risk_level,
                "reason": item.reason,
                "affected_sensors": item.affected_sensors,
            }
            for item in items
        ],
    }

