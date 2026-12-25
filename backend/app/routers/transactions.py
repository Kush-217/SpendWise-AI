"""Transaction management, categories, and user categorization rules endpoints."""

from __future__ import annotations

import math
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, case, desc, func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, CategoryRule, Transaction, User
from app.schemas import (
    BulkCategorizeRequest,
    CategoryOut,
    CategoryRuleCreate,
    CategoryRuleOut,
    TransactionCreate,
    TransactionListResponse,
    TransactionOut,
    TransactionUpdate,
)
from app.security import get_current_user
from app.services.categorizer import (
    CategorizationEngine,
    categorize_transaction,
    ensure_default_categories,
    learn_rule_from_correction,
    normalize_merchant_key,
)
from app.services.csv_parser import clean_description_and_merchant, compute_fingerprint
from app.services.ml_engine import run_anomaly_detection

router = APIRouter(tags=["Transactions & Categories"])


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_default_categories(db, current_user.id)
    cats = (
        db.query(Category)
        .filter(Category.user_id == current_user.id)
        .order_by(Category.name.asc())
        .all()
    )
    return [CategoryOut.model_validate(c) for c in cats]


@router.get("/category-rules", response_model=List[CategoryRuleOut])
def list_category_rules(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rules = (
        db.query(CategoryRule)
        .filter(CategoryRule.user_id == current_user.id)
        .order_by(CategoryRule.priority.desc(), CategoryRule.created_at.desc())
        .all()
    )
    return [CategoryRuleOut.model_validate(r) for r in rules]


@router.post("/category-rules", response_model=CategoryRuleOut, status_code=status.HTTP_201_CREATED)
def create_category_rule(
    payload: CategoryRuleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pattern = normalize_merchant_key(payload.pattern)
    if len(pattern) < 2:
        raise HTTPException(status_code=400, detail="Rule pattern must contain at least 2 alphanumeric characters.")
    existing = (
        db.query(CategoryRule)
        .filter(CategoryRule.user_id == current_user.id, CategoryRule.pattern == pattern)
        .first()
    )
    if existing:
        existing.category = payload.category
        existing.priority = payload.priority
        existing.source = "manual"
        db.commit()
        db.refresh(existing)
        return CategoryRuleOut.model_validate(existing)

    rule = CategoryRule(
        user_id=current_user.id,
        pattern=pattern,
        category=payload.category,
        priority=payload.priority,
        source="manual",
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return CategoryRuleOut.model_validate(rule)


@router.delete("/category-rules/{rule_id}")
def delete_category_rule(
    rule_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rule = (
        db.query(CategoryRule)
        .filter(CategoryRule.id == rule_id, CategoryRule.user_id == current_user.id)
        .first()
    )
    if not rule:
        raise HTTPException(status_code=404, detail="Category rule not found.")
    db.delete(rule)
    db.commit()
    return {"message": "Category rule deleted."}


@router.get("/transactions", response_model=TransactionListResponse)
def list_transactions(
    search: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None, max_length=80),
    txn_type: Optional[str] = Query(default=None, pattern="^(debit|credit)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    min_amount: Optional[float] = Query(default=None, ge=0),
    max_amount: Optional[float] = Query(default=None, ge=0),
    only_recurring: bool = False,
    only_anomalies: bool = False,
    sort_by: str = Query(default="txn_date", pattern="^(txn_date|amount|merchant|category|created_at)$"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Transaction).filter(Transaction.user_id == current_user.id)

    if search and search.strip():
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Transaction.merchant.ilike(term),
                Transaction.clean_description.ilike(term),
                Transaction.raw_description.ilike(term),
                Transaction.category.ilike(term),
                Transaction.reference_no.ilike(term),
            )
        )
    if category:
        q = q.filter(Transaction.category == category)
    if txn_type:
        q = q.filter(Transaction.txn_type == txn_type)
    if start_date:
        q = q.filter(Transaction.txn_date >= start_date)
    if end_date:
        q = q.filter(Transaction.txn_date <= end_date)
    if min_amount is not None:
        q = q.filter(Transaction.amount >= min_amount)
    if max_amount is not None:
        q = q.filter(Transaction.amount <= max_amount)
    if only_recurring:
        q = q.filter(Transaction.is_recurring.is_(True))
    if only_anomalies:
        q = q.filter(Transaction.is_anomaly.is_(True), Transaction.anomaly_dismissed.is_(False))

    # SQL-level aggregation avoids loading all matching rows into Python memory
    agg = q.with_entities(
        func.count(Transaction.id),
        func.coalesce(func.sum(case((Transaction.txn_type == "debit", Transaction.amount), else_=0)), 0),
        func.coalesce(func.sum(case((Transaction.txn_type == "credit", Transaction.amount), else_=0)), 0),
    ).first()
    total = int(agg[0] or 0)
    total_debits = round(float(agg[1] or 0), 2)
    total_credits = round(float(agg[2] or 0), 2)

    sort_col = getattr(Transaction, sort_by)
    order_expr = desc(sort_col) if sort_dir == "desc" else asc(sort_col)
    items = (
        q.order_by(order_expr, desc(Transaction.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    total_pages = max(1, math.ceil(total / page_size))

    return TransactionListResponse(
        items=[TransactionOut.model_validate(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        total_debits=total_debits,
        total_credits=total_credits,
    )


@router.post("/transactions", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean_desc, extracted_merchant = clean_description_and_merchant(payload.description)
    merchant = (payload.merchant or "").strip() or extracted_merchant

    if payload.category:
        category = payload.category.strip()
        cat_source = "user"
        cat_conf = 1.0
    else:
        category, cat_source, cat_conf = categorize_transaction(
            db, current_user.id, merchant, clean_desc, payload.txn_type
        )

    fp = compute_fingerprint(
        payload.txn_date, payload.amount, payload.txn_type, merchant, payload.reference_no, payload.description
    )
    txn = Transaction(
        user_id=current_user.id,
        txn_date=payload.txn_date,
        raw_description=payload.description.strip(),
        clean_description=clean_desc,
        merchant=merchant,
        amount=round(payload.amount, 2),
        txn_type=payload.txn_type,
        balance_after=payload.balance_after,
        reference_no=(payload.reference_no or "").strip() or None,
        category=category,
        category_source=cat_source,
        category_confidence=cat_conf,
        notes=(payload.notes or "").strip() or None,
        fingerprint=fp,
    )
    db.add(txn)

    if payload.save_rule and payload.category:
        learn_rule_from_correction(db, current_user.id, merchant, category, source="manual")

    db.commit()
    db.refresh(txn)
    run_anomaly_detection(db, current_user.id)
    db.refresh(txn)
    return TransactionOut.model_validate(txn)


@router.put("/transactions/{txn_id}", response_model=TransactionOut)
def update_transaction(
    txn_id: str,
    payload: TransactionUpdate,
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

    data = payload.model_dump(exclude_unset=True)
    save_rule = data.pop("save_rule", False)

    if "description" in data and data["description"]:
        raw = data.pop("description").strip()
        clean_desc, _ = clean_description_and_merchant(raw)
        txn.raw_description = raw
        txn.clean_description = clean_desc

    category_changed = False
    if "category" in data and data["category"]:
        txn.category = data.pop("category").strip()
        txn.category_source = "user"
        txn.category_confidence = 1.0
        category_changed = True

    for field, val in data.items():
        if isinstance(val, str):
            val = val.strip() or None if field == "notes" else val.strip()
        setattr(txn, field, val)

    txn.fingerprint = compute_fingerprint(
        txn.txn_date, float(txn.amount), txn.txn_type, txn.merchant, txn.reference_no, txn.raw_description
    )

    if category_changed and save_rule:
        learn_rule_from_correction(db, current_user.id, txn.merchant, txn.category, source="learned")

    db.commit()
    db.refresh(txn)
    return TransactionOut.model_validate(txn)


@router.post("/transactions/bulk-categorize")
def bulk_categorize(
    payload: BulkCategorizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    txns = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.id.in_(payload.transaction_ids),
        )
        .all()
    )
    if not txns:
        raise HTTPException(status_code=404, detail="No matching transactions found.")

    for t in txns:
        t.category = payload.category.strip()
        t.category_source = "user"
        t.category_confidence = 1.0
        if payload.save_rule:
            learn_rule_from_correction(db, current_user.id, t.merchant, t.category, source="learned")

    db.commit()
    return {"updated": len(txns), "category": payload.category.strip()}


@router.post("/transactions/recategorize-auto")
def auto_recategorize_uncategorized(
    only_other: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Re-run categorization rules on transactions not manually fixed by user."""
    q = db.query(Transaction).filter(Transaction.user_id == current_user.id)
    if only_other:
        q = q.filter(Transaction.category == "Other")
    else:
        q = q.filter(Transaction.category_source != "user")

    # Instantiate engine once per request instead of reloading rules/ML per row (fixes N+1)
    engine = CategorizationEngine.for_user(db, current_user.id, enable_ml=True)
    updated = 0
    for t in q.all():
        cat, src, conf, matched_rule = engine.categorize(t.merchant, t.clean_description, t.txn_type)
        if matched_rule is not None:
            matched_rule.match_count = (matched_rule.match_count or 0) + 1
        if cat != t.category or src != t.category_source:
            t.category = cat
            t.category_source = src
            t.category_confidence = conf
            updated += 1
    db.commit()
    return {"updated": updated}


@router.delete("/transactions/{txn_id}")
def delete_transaction(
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
    db.delete(txn)
    db.commit()
    return {"message": "Transaction deleted."}
