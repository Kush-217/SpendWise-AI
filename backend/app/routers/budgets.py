"""Budget planner and savings goals endpoints."""

from __future__ import annotations

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Budget, SavingsGoal, User
from app.schemas import (
    BudgetUpsertRequest,
    SavingsContributeRequest,
    SavingsGoalCreate,
    SavingsGoalOut,
    SavingsGoalUpdate,
)
from app.security import get_current_user
from app.services.analytics_engine import compute_budget_statuses, resolve_default_period

router = APIRouter(tags=["Budgets & Savings"])


def _goal_to_out(g: SavingsGoal) -> SavingsGoalOut:
    target = float(g.target_amount)
    current = float(g.current_amount)
    pct = round(min(100.0, (current / target) * 100), 1) if target > 0 else 0.0
    return SavingsGoalOut(
        id=g.id,
        title=g.title,
        target_amount=round(target, 2),
        current_amount=round(current, 2),
        monthly_target=float(g.monthly_target) if g.monthly_target is not None else None,
        target_date=g.target_date,
        category=g.category,
        status=g.status,
        notes=g.notes,
        is_demo=g.is_demo,
        progress_pct=pct,
        remaining_amount=round(max(0.0, target - current), 2),
        created_at=g.created_at,
    )


@router.get("/budgets")
def list_budgets(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not month:
        _, _, month = resolve_default_period(db, current_user.id)
    statuses = compute_budget_statuses(db, current_user.id, month)
    total_budget = next((b for b in statuses if b["category"] == "TOTAL"), None)
    cat_budgets = [b for b in statuses if b["category"] != "TOTAL"]
    return {
        "month": month,
        "total_budget": total_budget,
        "category_budgets": cat_budgets,
        "items": statuses,
        "alerts": [b for b in statuses if b["alert_level"] in ("warning", "exceeded")],
    }


@router.put("/budgets")
def upsert_budget(
    payload: BudgetUpsertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cat = payload.category.strip()
    existing = (
        db.query(Budget)
        .filter(Budget.user_id == current_user.id, Budget.month == payload.month, Budget.category == cat)
        .first()
    )
    if existing:
        existing.limit_amount = round(payload.limit_amount, 2)
        existing.alert_threshold = payload.alert_threshold
        existing.notes = (payload.notes or "").strip() or None
    else:
        existing = Budget(
            user_id=current_user.id,
            month=payload.month,
            category=cat,
            limit_amount=round(payload.limit_amount, 2),
            alert_threshold=payload.alert_threshold,
            notes=(payload.notes or "").strip() or None,
        )
        db.add(existing)
    db.commit()
    statuses = compute_budget_statuses(db, current_user.id, payload.month)
    match = next((b for b in statuses if b["category"] == cat), None)
    return match


@router.delete("/budgets/{budget_id}")
def delete_budget(
    budget_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    b = db.query(Budget).filter(Budget.id == budget_id, Budget.user_id == current_user.id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Budget not found.")
    db.delete(b)
    db.commit()
    return {"message": "Budget deleted."}


@router.get("/savings-goals")
def list_savings_goals(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    goals = (
        db.query(SavingsGoal)
        .filter(SavingsGoal.user_id == current_user.id)
        .order_by(SavingsGoal.status.asc(), SavingsGoal.created_at.desc())
        .all()
    )
    items = [_goal_to_out(g) for g in goals]
    total_target = round(sum(g.target_amount for g in items), 2)
    total_saved = round(sum(g.current_amount for g in items), 2)
    monthly_commitment = round(sum(g.monthly_target or 0.0 for g in items if g.status == "active"), 2)
    return {
        "items": items,
        "summary": {
            "total_goals": len(items),
            "completed_goals": sum(1 for g in items if g.status == "completed" or g.current_amount >= g.target_amount),
            "total_target": total_target,
            "total_saved": total_saved,
            "overall_progress_pct": round(min(100.0, (total_saved / total_target) * 100), 1) if total_target > 0 else 0.0,
            "monthly_target_total": monthly_commitment,
        },
    }


@router.post("/savings-goals", response_model=SavingsGoalOut, status_code=status.HTTP_201_CREATED)
def create_savings_goal(
    payload: SavingsGoalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    status_val = "completed" if payload.current_amount >= payload.target_amount else "active"
    goal = SavingsGoal(
        user_id=current_user.id,
        title=payload.title.strip(),
        target_amount=round(payload.target_amount, 2),
        current_amount=round(payload.current_amount, 2),
        monthly_target=round(payload.monthly_target, 2) if payload.monthly_target is not None else None,
        target_date=payload.target_date,
        category=payload.category.strip() or "General",
        status=status_val,
        notes=(payload.notes or "").strip() or None,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _goal_to_out(goal)


@router.put("/savings-goals/{goal_id}", response_model=SavingsGoalOut)
def update_savings_goal(
    goal_id: str,
    payload: SavingsGoalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = (
        db.query(SavingsGoal)
        .filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == current_user.id)
        .first()
    )
    if not goal:
        raise HTTPException(status_code=404, detail="Savings goal not found.")

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        if isinstance(val, str):
            val = val.strip() or None if field == "notes" else val.strip()
        setattr(goal, field, val)

    if float(goal.current_amount) >= float(goal.target_amount) and "status" not in data:
        goal.status = "completed"
    db.commit()
    db.refresh(goal)
    return _goal_to_out(goal)


@router.post("/savings-goals/{goal_id}/contribute", response_model=SavingsGoalOut)
def contribute_to_goal(
    goal_id: str,
    payload: SavingsContributeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = (
        db.query(SavingsGoal)
        .filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == current_user.id)
        .first()
    )
    if not goal:
        raise HTTPException(status_code=404, detail="Savings goal not found.")
    goal.current_amount = round(float(goal.current_amount) + payload.amount, 2)
    if float(goal.current_amount) >= float(goal.target_amount):
        goal.status = "completed"
    db.commit()
    db.refresh(goal)
    return _goal_to_out(goal)


@router.delete("/savings-goals/{goal_id}")
def delete_savings_goal(
    goal_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal = (
        db.query(SavingsGoal)
        .filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == current_user.id)
        .first()
    )
    if not goal:
        raise HTTPException(status_code=404, detail="Savings goal not found.")
    db.delete(goal)
    db.commit()
    return {"message": "Savings goal deleted."}
