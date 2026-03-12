from collections import defaultdict
from dataclasses import dataclass
import json
from typing import Any, Dict, List, Tuple

from flask import current_app

from .db import db
from .models import Log, RiskAssessment, RiskAssessmentItem, LlmError
from .services_llm import call_llm_with_retry


@dataclass
class MachineMetrics:
    machine_id: str
    count: int
    avg_temperature: float
    max_temperature: float
    avg_vibration: float
    max_vibration: float
    warning_count: int
    error_count: int


def _compute_metrics(logs: List[Log]) -> Dict[str, MachineMetrics]:
    buckets: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "temps": [],
            "vibs": [],
            "warnings": 0,
            "errors": 0,
        }
    )

    for log in logs:
        b = buckets[log.machine_id]
        b["temps"].append(log.temperature)
        b["vibs"].append(log.vibration)
        if log.status == "WARNING":
            b["warnings"] += 1
        elif log.status == "ERROR":
            b["errors"] += 1

    metrics: Dict[str, MachineMetrics] = {}
    for machine_id, vals in buckets.items():
        temps = vals["temps"]
        vibs = vals["vibs"]
        metrics[machine_id] = MachineMetrics(
            machine_id=machine_id,
            count=len(temps),
            avg_temperature=sum(temps) / len(temps),
            max_temperature=max(temps),
            avg_vibration=sum(vibs) / len(vibs),
            max_vibration=max(vibs),
            warning_count=vals["warnings"],
            error_count=vals["errors"],
        )
    return metrics


def _build_prompt(metrics: Dict[str, MachineMetrics]) -> str:
    lines = [
        "You are given summarized sensor logs per machine.",
        "Each machine has temperature (°F), vibration (g), and status counts.",
        "Identify the top 3 at-risk machines on the manufacturing floor.",
        "Risk should increase with higher temperatures, higher vibration, and more WARNING/ERROR statuses.",
        "Return ONLY a JSON array of objects with this exact schema:",
        '{"machine_id": "...", "risk_level": "low|medium|high", '
        '"reason": "...", "affected_sensors": ["temperature","vibration","status"]}',
        "If a machine is not at risk, you may still include it with risk_level='low', "
        "but DO NOT say 'all sensors normal' if risk_level is 'high'.",
        "",
        "Machine summaries:",
    ]

    for m in metrics.values():
        lines.append(
            f"- {m.machine_id}: count={m.count}, "
            f"avg_temp={m.avg_temperature:.2f}, max_temp={m.max_temperature:.2f}, "
            f"avg_vib={m.avg_vibration:.3f}, max_vib={m.max_vibration:.3f}, "
            f"warnings={m.warning_count}, errors={m.error_count}"
        )

    return "\n".join(lines)


def _logical_validation(
    item: Dict[str, Any],
    metrics: MachineMetrics,
) -> List[str]:
    """Check for contradictions between risk level and underlying metrics/reason."""
    issues: List[str] = []

    risk = item.get("risk_level")
    reason = (item.get("reason") or "").lower()

    safe_temp = metrics.max_temperature < 80.0
    safe_vib = metrics.max_vibration < 0.1
    no_issues = metrics.warning_count == 0 and metrics.error_count == 0
    clearly_risky = (
        not safe_temp
        or not safe_vib
        or metrics.warning_count > 0
        or metrics.error_count > 0
    )

    if risk == "high" and safe_temp and safe_vib and no_issues:
        issues.append("High risk claimed but all metrics within safe thresholds.")

    if risk in {"medium", "high"} and ("all sensors normal" in reason or "no issues" in reason):
        issues.append("Reason text contradicts risk level (claims all normal/no issues).")

    if risk == "low" and clearly_risky:
        issues.append(
            "Low risk claimed despite elevated temperature/vibration and/or WARNING/ERROR logs."
        )

    return issues


def run_risk_assessment() -> Tuple[RiskAssessment, List[RiskAssessmentItem]]:
    """Compute metrics over all historical logs, call LLM, validate, and persist assessment."""
    logs = Log.query.order_by(Log.timestamp.asc()).all()
    if not logs:
        raise ValueError("No logs found.")

    metrics_map = _compute_metrics(logs)
    prompt = _build_prompt(metrics_map)

    raw_response, parsed, validation_status = call_llm_with_retry(prompt)

    # For historical context, use the earliest and latest timestamps in the dataset.
    start_time = logs[0].timestamp
    end_time = logs[-1].timestamp

    assessment = RiskAssessment(
        time_window_start=start_time,
        time_window_end=end_time,
        summary_payload=prompt,
        ai_response=raw_response,
        validation_status=validation_status,
    )
    db.session.add(assessment)
    db.session.flush()

    items: List[RiskAssessmentItem] = []
    logical_issues: List[str] = []

    if validation_status == "valid":
        for item in parsed:
            machine_id = item["machine_id"]
            m = metrics_map.get(machine_id)
            if not m:
                # Machine not in metrics; log and skip
                logical_issues.append(f"LLM returned unknown machine_id {machine_id}.")
                continue

            item_issues = _logical_validation(item, m)
            if item_issues:
                logical_issues.extend(item_issues)

            ri = RiskAssessmentItem(
                assessment_id=assessment.id,
                machine_id=machine_id,
                risk_level=item["risk_level"],
                reason=item["reason"],
                affected_sensors=json.dumps(item["affected_sensors"]),
            )
            items.append(ri)
            db.session.add(ri)

    if logical_issues and validation_status == "valid":
        validation_status = "logical_contradiction"
        assessment.validation_status = validation_status
        assessment.notes = "; ".join(logical_issues)

        err = LlmError(
            assessment_id=assessment.id,
            error_type="logical_contradiction",
            raw_response=raw_response,
            details=assessment.notes,
        )
        db.session.add(err)

    db.session.commit()

    # Reload items to ensure consistency
    items = RiskAssessmentItem.query.filter_by(assessment_id=assessment.id).all()
    return assessment, items

