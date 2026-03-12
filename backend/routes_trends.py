from flask import Blueprint, jsonify, request

from .models import RiskAssessment, RiskAssessmentItem

trends_bp = Blueprint("trends", __name__)


@trends_bp.get("")
def list_assessments():
    page = int(request.args.get("page", 1))
    page_size = min(int(request.args.get("page_size", 20)), 200)

    query = RiskAssessment.query.order_by(RiskAssessment.created_at.desc())
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)

    items = [
        {
            "id": ra.id,
            "created_at": ra.created_at.isoformat() if ra.created_at else None,
            "time_window_start": ra.time_window_start.isoformat()
            if ra.time_window_start
            else None,
            "time_window_end": ra.time_window_end.isoformat() if ra.time_window_end else None,
            "validation_status": ra.validation_status,
            "notes": ra.notes,
        }
        for ra in pagination.items
    ]

    return jsonify(
        {
            "items": items,
            "page": pagination.page,
            "page_size": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
        }
    )


@trends_bp.get("/<int:assessment_id>")
def get_assessment(assessment_id: int):
    ra = RiskAssessment.query.get_or_404(assessment_id)
    items = RiskAssessmentItem.query.filter_by(assessment_id=assessment_id).all()

    return jsonify(
        {
            "id": ra.id,
            "created_at": ra.created_at.isoformat() if ra.created_at else None,
            "time_window_start": ra.time_window_start.isoformat()
            if ra.time_window_start
            else None,
            "time_window_end": ra.time_window_end.isoformat() if ra.time_window_end else None,
            "validation_status": ra.validation_status,
            "notes": ra.notes,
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
    )

