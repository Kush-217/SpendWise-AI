"""Dashboard, Expense Analytics, Predictions, Anomalies, and Insights endpoints."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Transaction, User
from app.schemas import TransactionOut
from app.security import get_current_user
from app.services.analytics_engine import build_dashboard_summary, build_financial_insights
from app.services.ml_engine import predict_next_month_spending, run_anomaly_detection

router = APIRouter(prefix="/analytics", tags=["Analytics & Data Science"])


@router.get("/dashboard")
def get_dashboard(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    search: Optional[str] = Query(default=None, max_length=120),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_dashboard_summary(
        db,
        current_user.id,
        start_date=start_date,
        end_date=end_date,
        month=month,
        search=search,
    )


@router.get("/predictions")
def get_predictions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return predict_next_month_spending(db, current_user.id)


@router.get("/anomalies")
def list_anomalies(
    include_dismissed: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Transaction).filter(
        Transaction.user_id == current_user.id,
        Transaction.is_anomaly.is_(True),
    )
    if not include_dismissed:
        q = q.filter(Transaction.anomaly_dismissed.is_(False))
    items = q.order_by(Transaction.anomaly_score.desc().nullslast(), Transaction.txn_date.desc()).all()
    return {
        "count": len(items),
        "items": [TransactionOut.model_validate(t) for t in items],
    }


@router.post("/anomalies/detect")
def detect_anomalies(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flagged = run_anomaly_detection(db, current_user.id)
    return {
        "flagged_count": len(flagged),
        "items": [TransactionOut.model_validate(t) for t in flagged],
    }


@router.post("/anomalies/{txn_id}/dismiss")
def dismiss_anomaly(
    txn_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    txn = (
        db.query(Transaction)
        .filter(Transaction.id == txn_id, Transaction.user_id == current_user.id)
        .first()
    )
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    txn.anomaly_dismissed = True
    db.commit()
    return {"message": "Alert dismissed.", "transaction_id": txn.id}


@router.get("/insights")
def get_insights(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_financial_insights(db, current_user.id, month=month)
