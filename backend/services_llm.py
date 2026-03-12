import json
from typing import Any, Dict, List, Tuple

import requests
from flask import current_app

from .config import get_config
from .models import LlmError
from .db import db


class LlmValidationError(Exception):
    pass


def _extract_responses_text(data: Any) -> str:
    # Prefer the convenience field if present.
    if isinstance(data, dict) and isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"]

    # Fallback: walk the structured output.
    try:
        output = data["output"]
        for item in output:
            for content in item.get("content", []):
                if content.get("type") in {"output_text", "text"} and isinstance(content.get("text"), str):
                    if content["text"].strip():
                        return content["text"]
    except Exception:  # noqa: BLE001
        pass

    raise LlmValidationError(f"Unexpected Responses API shape: {data}")


def _call_llm(prompt: str) -> str:
    cfg = get_config()
    url = cfg.llm_endpoint_url

    system_text = (
        "You are an industrial maintenance assistant analyzing sensor logs. "
        "You MUST respond ONLY with JSON, no additional text."
    )

    # OpenAI Responses API payload
    payload = {
        "model": cfg.llm_model,
        "input": [
            {"role": "system", "content": [{"type": "input_text", "text": system_text}]},
            {"role": "user", "content": [{"type": "input_text", "text": prompt}]},
        ],
    }
    headers = {"Authorization": f"Bearer {cfg.openai_api_key}"}
    timeout = 60

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
        if resp.status_code >= 400:
            current_app.logger.error("LLM HTTP %s response: %s", resp.status_code, resp.text)
        resp.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        current_app.logger.error("LLM HTTP error: %s", exc)
        raise

    data = resp.json()
    return _extract_responses_text(data)


def _parse_llm_json(raw_text: str) -> List[Dict[str, Any]]:
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise LlmValidationError(f"Malformed JSON from LLM: {exc}") from exc

    if not isinstance(parsed, list):
        raise LlmValidationError("Top-level LLM JSON must be a list.")

    required_keys = {"machine_id", "risk_level", "reason", "affected_sensors"}
    for idx, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise LlmValidationError(f"Item {idx} is not an object.")
        missing = required_keys - set(item.keys())
        if missing:
            raise LlmValidationError(f"Item {idx} missing keys: {missing}")
        if item["risk_level"] not in {"low", "medium", "high"}:
            raise LlmValidationError(f"Item {idx} has invalid risk_level: {item['risk_level']}")
        sensors = item.get("affected_sensors")
        if not isinstance(sensors, list) or not sensors:
            raise LlmValidationError(f"Item {idx} has invalid affected_sensors.")
        for s in sensors:
            if s not in {"temperature", "vibration", "status"}:
                raise LlmValidationError(f"Item {idx} has unsupported sensor: {s}")

    return parsed


def call_llm_with_retry(prompt: str) -> Tuple[str, List[Dict[str, Any]], str]:
    """
    Call the LLM once, validate JSON, retry once on validation error.

    Returns:
        raw_text: raw content from last LLM call
        parsed: parsed and validated JSON list
        validation_status: 'valid' or specific error label
    """
    errors: List[str] = []

    for attempt in range(2):
        raw = _call_llm(prompt)
        try:
            parsed = _parse_llm_json(raw)
            return raw, parsed, "valid"
        except LlmValidationError as exc:
            msg = str(exc)
            errors.append(msg)
            current_app.logger.warning("LLM validation failed (attempt %s): %s", attempt + 1, msg)
            if attempt == 0:
                # Strengthen prompt and retry
                prompt = (
                    prompt
                    + "\n\nIMPORTANT: Return ONLY a JSON array like "
                    "[{\"machine_id\":\"MCH-01\",\"risk_level\":\"high\",\"reason\":\"...\","
                    "\"affected_sensors\":[\"temperature\",\"vibration\"]}]. "
                    "Do not include any explanation outside the JSON."
                )
                continue

            # Second failure; log error and propagate status
            err = LlmError(
                assessment_id=None,
                error_type="malformed_json",
                raw_response=raw,
                details="; ".join(errors),
            )
            db.session.add(err)
            db.session.commit()
            return raw, [], "malformed_json"

    # Should not reach here
    return "", [], "malformed_json"

