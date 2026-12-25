"""Bank statement CSV import endpoints (upload, preview, remap, confirm, cancel, history)."""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Dict, List, Set

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import ImportHistory, Transaction, User
from app.schemas import (
    ColumnMapping,
    ImportConfirmRequest,
    ImportHistoryOut,
    ImportPreviewResponse,
    ImportRemapRequest,
)
from app.security import get_client_ip, get_current_user, rate_limiter
from app.services.categorizer import CategorizationEngine
from app.services.csv_parser import (
    compute_file_hash,
    compute_fingerprint,
    detect_bank_label,
    detect_column_mapping,
    parse_csv_table,
    process_csv_rows,
)
from app.services.ml_engine import run_anomaly_detection
from app.services.subscription_detector import detect_subscriptions_for_user

router = APIRouter(prefix="/imports", tags=["CSV Import"])

def _get_pending_dir() -> Path:
    return get_settings().pending_dir_path


# Per-user in-process lock prevents concurrent CSV confirms from racing duplicate checks
_USER_IMPORT_LOCKS_GUARD = Lock()
_USER_IMPORT_LOCKS: Dict[str, Lock] = defaultdict(Lock)


def _get_user_import_lock(user_id: str) -> Lock:
    with _USER_IMPORT_LOCKS_GUARD:
        return _USER_IMPORT_LOCKS[user_id]


def _pending_file_path(import_id: str) -> Path:
    # Strict UUID-safe filename validation to block path traversal
    if not re.fullmatch(r"[0-9a-fA-F\-]{36}", import_id):
        raise HTTPException(status_code=400, detail="Invalid import identifier.")
    pending_dir = _get_pending_dir()
    pending_dir.mkdir(parents=True, exist_ok=True)
    resolved = (pending_dir / f"{import_id}.csv").resolve()
    if pending_dir.resolve() not in resolved.parents:
        raise HTTPException(status_code=400, detail="Invalid file path.")
    return resolved


def _safe_filename(raw_name: str | None) -> str:
    name = Path(raw_name or "statement.csv").name
    name = re.sub(r"[^A-Za-z0-9._\- ]+", "_", name).strip()
    return name[:180] or "statement.csv"


def _existing_fingerprints(db: Session, user_id: str) -> Set[str]:
    return {
        row[0]
        for row in db.query(Transaction.fingerprint).filter(Transaction.user_id == user_id).all()
    }


def _delete_pending_file(import_id: str) -> None:
    try:
        path = _pending_file_path(import_id)
        if path.exists():
            path.unlink()
    except Exception:
        pass


def _cleanup_stale_pending_files(max_age_seconds: int = 86400) -> None:
    """Remove abandoned pending CSV uploads older than max_age_seconds."""
    pending_dir = _get_pending_dir()
    if not pending_dir.exists():
        return
    cutoff = time.time() - max_age_seconds
    for f in pending_dir.glob("*.csv"):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
        except OSError:
            pass


@router.post("/preview", response_model=ImportPreviewResponse)
async def upload_and_preview_csv(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.check(f"upload:{ip}", limit=settings.rate_limit_upload_per_min)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many CSV uploads. Please wait a minute before retrying.",
            headers={"Retry-After": str(retry_after)},
        )

    safe_name = _safe_filename(file.filename)
    if not safe_name.lower().endswith((".csv", ".txt")):
        raise HTTPException(status_code=400, detail="Only .csv (or delimited .txt) bank statements are accepted.")

    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size limit of {settings.max_upload_mb} MB.",
        )
    if not content.strip():
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    try:
        headers, data_rows = parse_csv_table(content, max_rows=settings.max_csv_rows)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    file_hash = compute_file_hash(content)
    already_imported = (
        db.query(ImportHistory)
        .filter(
            ImportHistory.user_id == current_user.id,
            ImportHistory.file_hash == file_hash,
            ImportHistory.status == "completed",
        )
        .first()
        is not None
    )

    mapping = detect_column_mapping(headers)
    bank_label = detect_bank_label(headers, safe_name)

    categorizer = CategorizationEngine.for_user(db, current_user.id)
    fps = _existing_fingerprints(db, current_user.id)

    try:
        preview_rows, errors, valid_count, dup_count, err_count = process_csv_rows(
            headers, data_rows, mapping, fps, categorizer
        )
    except ValueError:
        # Allow user to manually map columns if auto-detection could not identify required fields
        preview_rows, errors, valid_count, dup_count, err_count = [], [], 0, 0, len(data_rows)
        errors.append({
            "row_number": 0,
            "error": "Could not auto-detect all required columns. Please map Date, Description, and Debit/Credit or Amount manually.",
            "raw": ", ".join(headers[:8]),
        })

    record = ImportHistory(
        user_id=current_user.id,
        filename=safe_name,
        file_hash=file_hash,
        bank_label=bank_label,
        status="pending",
        column_mapping_json=mapping.model_dump_json(),
        total_rows=len(data_rows),
        imported_count=0,
        duplicate_count=dup_count,
        error_count=err_count,
        errors_json=json.dumps(errors[:100]),
        raw_headers_json=json.dumps(headers),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    _cleanup_stale_pending_files()
    pending_path = _pending_file_path(record.id)
    pending_path.write_bytes(content)

    return ImportPreviewResponse(
        import_id=record.id,
        filename=safe_name,
        bank_label=bank_label,
        headers=headers,
        detected_mapping=mapping,
        total_rows=len(data_rows),
        valid_count=valid_count,
        duplicate_count=dup_count,
        error_count=err_count,
        preview_rows=preview_rows[:250],
        errors=errors[:100],
        file_already_imported=already_imported,
    )


@router.post("/{import_id}/remap", response_model=ImportPreviewResponse)
def remap_csv_columns(
    import_id: str,
    payload: ImportRemapRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(ImportHistory)
        .filter(ImportHistory.id == import_id, ImportHistory.user_id == current_user.id)
        .first()
    )
    if not record or record.status != "pending":
        raise HTTPException(status_code=404, detail="Pending import session not found.")

    pending_path = _pending_file_path(record.id)
    if not pending_path.exists():
        raise HTTPException(status_code=410, detail="Uploaded CSV session expired. Please upload the file again.")

    settings = get_settings()
    headers, data_rows = parse_csv_table(pending_path.read_bytes(), max_rows=settings.max_csv_rows)
    categorizer = CategorizationEngine.for_user(db, current_user.id)
    fps = _existing_fingerprints(db, current_user.id)

    try:
        preview_rows, errors, valid_count, dup_count, err_count = process_csv_rows(
            headers, data_rows, payload.mapping, fps, categorizer
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    record.column_mapping_json = payload.mapping.model_dump_json()
    record.duplicate_count = dup_count
    record.error_count = err_count
    record.errors_json = json.dumps(errors[:100])
    db.commit()

    return ImportPreviewResponse(
        import_id=record.id,
        filename=record.filename,
        bank_label=record.bank_label,
        headers=headers,
        detected_mapping=payload.mapping,
        total_rows=len(data_rows),
        valid_count=valid_count,
        duplicate_count=dup_count,
        error_count=err_count,
        preview_rows=preview_rows[:250],
        errors=errors[:100],
        file_already_imported=False,
    )


@router.post("/{import_id}/confirm")
def confirm_csv_import(
    import_id: str,
    payload: ImportConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Atomic conditional state transition prevents double-importing the same session concurrently
    claim = db.execute(
        update(ImportHistory)
        .where(
            ImportHistory.id == import_id,
            ImportHistory.user_id == current_user.id,
            ImportHistory.status == "pending",
        )
        .values(status="processing")
    )
    if claim.rowcount != 1:
        db.rollback()
        existing = (
            db.query(ImportHistory)
            .filter(ImportHistory.id == import_id, ImportHistory.user_id == current_user.id)
            .first()
        )
        if not existing:
            raise HTTPException(status_code=404, detail="Pending import session not found.")
        raise HTTPException(status_code=409, detail=f"Import session is already '{existing.status}'.")
    db.commit()

    record = (
        db.query(ImportHistory)
        .filter(ImportHistory.id == import_id, ImportHistory.user_id == current_user.id)
        .first()
    )

    pending_path = _pending_file_path(record.id)
    if not pending_path.exists():
        record.status = "failed"
        db.commit()
        raise HTTPException(status_code=410, detail="Uploaded CSV file is no longer available. Please re-upload.")

    user_lock = _get_user_import_lock(current_user.id)
    with user_lock:
        try:
            mapping = payload.mapping or ColumnMapping.model_validate_json(record.column_mapping_json or "{}")
            settings = get_settings()
            headers, data_rows = parse_csv_table(pending_path.read_bytes(), max_rows=settings.max_csv_rows)
            categorizer = CategorizationEngine.for_user(db, current_user.id)
            fps = _existing_fingerprints(db, current_user.id) if payload.skip_duplicates else set()

            rows, errors, _valid_count, dup_count, err_count = process_csv_rows(
                headers, data_rows, mapping, fps, categorizer
            )
        except ValueError as exc:
            record.status = "pending"
            db.commit()
            raise HTTPException(status_code=400, detail=str(exc))

        try:
            imported_count = 0
            for row in rows:
                if row.status == "error":
                    continue
                if row.status == "duplicate" and payload.skip_duplicates:
                    continue
                if not row.txn_date or row.amount is None or not row.txn_type:
                    continue

                txn_dt = date.fromisoformat(row.txn_date)
                cat, cat_src, cat_conf, matched_rule = categorizer.categorize(
                    row.merchant, row.clean_description, row.txn_type
                )
                if matched_rule is not None:
                    matched_rule.match_count = (matched_rule.match_count or 0) + 1

                fp = compute_fingerprint(
                    txn_dt, row.amount, row.txn_type, row.merchant, row.reference_no, row.raw_description
                )
                db.add(
                    Transaction(
                        user_id=current_user.id,
                        import_id=record.id,
                        txn_date=txn_dt,
                        raw_description=row.raw_description,
                        clean_description=row.clean_description,
                        merchant=row.merchant,
                        amount=row.amount,
                        txn_type=row.txn_type,
                        balance_after=row.balance_after,
                        reference_no=row.reference_no,
                        category=cat,
                        category_source=cat_src,
                        category_confidence=cat_conf,
                        is_demo=False,
                        fingerprint=fp,
                    )
                )
                imported_count += 1

            record.status = "completed"
            record.bank_label = payload.bank_label or record.bank_label
            record.column_mapping_json = mapping.model_dump_json()
            record.imported_count = imported_count
            record.duplicate_count = dup_count
            record.error_count = err_count
            record.errors_json = json.dumps(errors[:100])
            record.completed_at = datetime.now(timezone.utc)
            db.commit()
        except Exception:
            db.rollback()
            record_retry = db.query(ImportHistory).filter(ImportHistory.id == import_id).first()
            if record_retry:
                record_retry.status = "pending"
                db.commit()
            raise

    _delete_pending_file(record.id)

    # Refresh intelligence automatically after import
    detected_subs = detect_subscriptions_for_user(db, current_user.id, persist=True)
    anomalies = run_anomaly_detection(db, current_user.id)

    return {
        "import_id": record.id,
        "status": "completed",
        "filename": record.filename,
        "total_rows": record.total_rows,
        "imported_count": imported_count,
        "duplicate_count": dup_count,
        "error_count": err_count,
        "errors": errors[:50],
        "subscriptions_detected": len(detected_subs),
        "anomalies_flagged": len(anomalies),
    }


@router.post("/{import_id}/cancel")
def cancel_csv_import(
    import_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(ImportHistory)
        .filter(ImportHistory.id == import_id, ImportHistory.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Import record not found.")
    if record.status == "pending":
        record.status = "cancelled"
        record.completed_at = datetime.now(timezone.utc)
        db.commit()
    _delete_pending_file(record.id)
    return {"import_id": record.id, "status": record.status}


@router.get("/history", response_model=List[ImportHistoryOut])
def get_import_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    records = (
        db.query(ImportHistory)
        .filter(ImportHistory.user_id == current_user.id)
        .order_by(ImportHistory.created_at.desc())
        .limit(50)
        .all()
    )
    return [ImportHistoryOut.model_validate(r) for r in records]
