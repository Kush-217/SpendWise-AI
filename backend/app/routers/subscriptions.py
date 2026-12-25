"""Subscription manager and recurring payment detection endpoints."""

from __future__ import annotations

from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Subscription, User
from app.schemas import SubscriptionCreate, SubscriptionOut, SubscriptionUpdate
from app.security import get_current_user
from app.services.subscription_detector import (
    advance_date,
    compute_annual_cost,
    detect_subscriptions_for_user,
)

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


@router.get("", response_model=dict)
def list_subscriptions(
    status_filter: Optional[str] = Query(default=None, alias="status", pattern="^(active|paused|cancelled)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Subscription).filter(Subscription.user_id == current_user.id)
    if status_filter:
        q = q.filter(Subscription.status == status_filter)
    subs = q.order_by(Subscription.status.asc(), Subscription.next_payment_date.asc().nullslast()).all()

    active_subs = [s for s in subs if s.status == "active"]
    annual_total = round(sum(float(s.annual_cost) for s in active_subs), 2)
    monthly_total = round(annual_total / 12.0, 2)
    today = date.today()
    upcoming_window = today + timedelta(days=30)
    upcoming = [
        SubscriptionOut.model_validate(s)
        for s in active_subs
        if s.next_payment_date and today <= s.next_payment_date <= upcoming_window
    ]

    return {
        "items": [SubscriptionOut.model_validate(s) for s in subs],
        "summary": {
            "total_count": len(subs),
            "active_count": len(active_subs),
            "detected_pending_confirmation": sum(1 for s in subs if s.origin == "detected" and not s.is_confirmed),
            "monthly_estimated_cost": monthly_total,
            "annual_estimated_cost": annual_total,
        },
        "upcoming_30_days": upcoming,
    }


@router.post("/detect")
def run_subscription_detection(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    detected = detect_subscriptions_for_user(db, current_user.id, persist=True)
    return {
        "detected_count": len(detected),
        "items": [SubscriptionOut.model_validate(s) for s in detected],
        "note": "Auto-detected subscriptions are flagged for review and are never cancelled automatically.",
    }


@router.post("", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED)
def create_subscription(
    payload: SubscriptionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    annual_cost = compute_annual_cost(payload.amount, payload.frequency)
    next_date = payload.next_payment_date or advance_date(payload.last_payment_date or date.today(), payload.frequency)
    sub = Subscription(
        user_id=current_user.id,
        name=payload.name.strip(),
        merchant=payload.merchant.strip(),
        amount=round(payload.amount, 2),
        frequency=payload.frequency,
        last_payment_date=payload.last_payment_date,
        next_payment_date=next_date,
        annual_cost=annual_cost,
        category=payload.category.strip(),
        origin="manual",
        is_confirmed=True,
        status=payload.status,
        confidence=1.0,
        occurrence_count=1,
        notes=(payload.notes or "").strip() or None,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return SubscriptionOut.model_validate(sub)


@router.put("/{sub_id}", response_model=SubscriptionOut)
def update_subscription(
    sub_id: str,
    payload: SubscriptionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = (
        db.query(Subscription)
        .filter(Subscription.id == sub_id, Subscription.user_id == current_user.id)
        .first()
    )
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        if isinstance(val, str):
            val = val.strip() or None if field == "notes" else val.strip()
        setattr(sub, field, val)

    sub.annual_cost = compute_annual_cost(float(sub.amount), sub.frequency)
    db.commit()
    db.refresh(sub)
    return SubscriptionOut.model_validate(sub)


@router.delete("/{sub_id}")
def delete_subscription(
    sub_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = (
        db.query(Subscription)
        .filter(Subscription.id == sub_id, Subscription.user_id == current_user.id)
        .first()
    )
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")
    db.delete(sub)
    db.commit()
    return {"message": "Subscription deleted."}
