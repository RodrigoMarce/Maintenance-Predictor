import csv
from datetime import datetime
from io import StringIO

from flask import Blueprint, current_app, jsonify, request

from .db import db
from .models import Log

logs_bp = Blueprint("logs", __name__)


@logs_bp.post("/upload")
def upload_logs():
    if "file" not in request.files:
        return jsonify({"error": "Missing file field"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    try:
        stream = StringIO(file.stream.read().decode("utf-8"))
    except UnicodeDecodeError:
        return jsonify({"error": "File must be UTF-8 encoded"}), 400

    reader = csv.DictReader(stream)
    expected_headers = {"timestamp", "machine_id", "temperature", "vibration", "status"}
    if set(reader.fieldnames or []) != expected_headers:
        return (
            jsonify(
                {
                    "error": "Invalid CSV headers",
                    "expected": sorted(expected_headers),
                    "received": reader.fieldnames,
                }
            ),
            400,
        )

    inserted = 0
    skipped = 0
    errors = 0
    batch = []

    for row in reader:
        try:
            ts = datetime.fromisoformat(row["timestamp"])
            temp = float(row["temperature"])
            vib = float(row["vibration"])
            status = row["status"].upper()
            if status not in {"OPERATIONAL", "WARNING", "ERROR"}:
                raise ValueError(f"Invalid status {status}")
        except Exception as exc:  # noqa: BLE001
            current_app.logger.warning("Skipping invalid row: %s", exc)
            errors += 1
            continue

        log = Log(
            timestamp=ts,
            machine_id=row["machine_id"],
            temperature=temp,
            vibration=vib,
            status=status,
        )
        batch.append(log)

    try:
        for log in batch:
            db.session.add(log)
            try:
                db.session.flush()
                inserted += 1
            except Exception:  # noqa: BLE001
                db.session.rollback()
                skipped += 1
        db.session.commit()
    except Exception as exc:  # noqa: BLE001
        current_app.logger.error("Failed to persist logs: %s", exc)
        db.session.rollback()
        return jsonify({"error": "Failed to persist logs"}), 500

    return jsonify({"inserted": inserted, "skipped": skipped, "errors": errors}), 200


@logs_bp.get("")
def list_logs():
    page = int(request.args.get("page", 1))
    page_size = min(int(request.args.get("page_size", 50)), 500)
    machine_id = request.args.get("machine_id")
    status = request.args.get("status")

    query = Log.query
    if machine_id:
        query = query.filter_by(machine_id=machine_id)
    if status:
        query = query.filter_by(status=status.upper())

    query = query.order_by(Log.timestamp.desc())
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)

    items = [
        {
            "id": log.id,
            "timestamp": log.timestamp.isoformat(),
            "machine_id": log.machine_id,
            "temperature": log.temperature,
            "vibration": log.vibration,
            "status": log.status,
        }
        for log in pagination.items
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

