"""Smart recurring transaction & subscription detection engine.

Analyzes debit history for:
- Merchant similarity (normalized key + difflib SequenceMatcher clustering)
- Payment interval consistency (weekly, monthly, quarterly, yearly)
- Amount stability (coefficient of variation)
- Detection confidence scoring

Never modifies or cancels real-world subscriptions; strictly distinguishes
auto-detected subscriptions from manually confirmed/added ones.
"""

from __future__ import annotations

import difflib
import math
import re
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models import Subscription, Transaction

FREQUENCY_DAYS = {
    "weekly": 7,
    "monthly": 30,
    "quarterly": 91,
    "yearly": 365,
}

FREQUENCY_ANNUAL_MULTIPLIER = {
    "weekly": 52.0,
    "monthly": 12.0,
    "quarterly": 4.0,
    "yearly": 1.0,
}

INTERVAL_RANGES: List[Tuple[str, int, int, int]] = [
    ("weekly", 5, 9, 7),
    ("monthly", 25, 36, 30),
    ("quarterly", 82, 100, 91),
    ("yearly", 350, 380, 365),
]


def compute_annual_cost(amount: float, frequency: str) -> float:
    mult = FREQUENCY_ANNUAL_MULTIPLIER.get(frequency, 12.0)
    return round(float(amount) * mult, 2)


def advance_date(last_date: Optional[date], frequency: str) -> Optional[date]:
    if not last_date:
        return None
    days = FREQUENCY_DAYS.get(frequency, 30)
    return last_date + timedelta(days=days)


def _merchant_cluster_key(merchant: str) -> str:
    low = re.sub(r"[^a-z0-9\s]", " ", (merchant or "").lower())
    low = re.sub(r"\b(india|pvt|ltd|com|in|co|bill|pay|payment|online|subs?|monthly|recurring)\b", " ", low)
    low = re.sub(r"\s+", " ", low).strip()
    return low or (merchant or "").lower().strip()


def _cluster_transactions(txns: List[Transaction]) -> List[List[Transaction]]:
    clusters: List[Tuple[str, List[Transaction]]] = []
    for txn in txns:
        key = _merchant_cluster_key(txn.merchant)
        if not key or len(key) < 2:
            continue
        matched_idx: Optional[int] = None
        for idx, (cluster_key, _items) in enumerate(clusters):
            if key == cluster_key or (len(key) >= 4 and len(cluster_key) >= 4 and (key in cluster_key or cluster_key in key)):
                matched_idx = idx
                break
            if difflib.SequenceMatcher(None, key, cluster_key).ratio() >= 0.84:
                matched_idx = idx
                break
        if matched_idx is not None:
            clusters[matched_idx][1].append(txn)
        else:
            clusters.append((key, [txn]))
    return [items for _, items in clusters if len(items) >= 2]


def _classify_interval(intervals: List[int]) -> Tuple[Optional[str], float]:
    """Return (frequency, interval_regularity_score 0..1)."""
    if not intervals:
        return None, 0.0
    sorted_iv = sorted(intervals)
    median_iv = sorted_iv[len(sorted_iv) // 2]

    for freq, low, high, target in INTERVAL_RANGES:
        if low <= median_iv <= high:
            in_range = sum(1 for iv in intervals if low <= iv <= high)
            ratio = in_range / len(intervals)
            spread = sum(abs(iv - target) for iv in intervals) / (len(intervals) * target)
            score = max(0.0, min(1.0, ratio * (1.0 - min(spread, 0.5))))
            return freq, round(score, 2)
    return None, 0.0


def detect_subscriptions_for_user(db: Session, user_id: str, persist: bool = True) -> List[Subscription]:
    """Scan debit transactions and upsert detected recurring subscriptions."""
    txns = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id, Transaction.txn_type == "debit")
        .order_by(Transaction.txn_date.asc())
        .all()
    )
    if not txns:
        return []

    clusters = _cluster_transactions(txns)
    existing_subs = db.query(Subscription).filter(Subscription.user_id == user_id).all()
    existing_by_key: Dict[str, Subscription] = {
        _merchant_cluster_key(s.merchant): s for s in existing_subs
    }

    # Skip generic non-subscription categories unless merchant matches subscription keywords
    non_sub_categories = {"Food & Dining", "Shopping", "Travel", "Transportation", "Transfers"}
    detected_results: List[Subscription] = []
    recurring_txn_ids = set()

    for group in clusters:
        group_sorted = sorted(group, key=lambda t: t.txn_date)
        # Filter out same-day duplicate charges
        dedup_dates: List[Transaction] = []
        for t in group_sorted:
            if not dedup_dates or t.txn_date != dedup_dates[-1].txn_date:
                dedup_dates.append(t)
        if len(dedup_dates) < 2:
            continue

        intervals = [
            (dedup_dates[i].txn_date - dedup_dates[i - 1].txn_date).days
            for i in range(1, len(dedup_dates))
        ]
        frequency, interval_score = _classify_interval(intervals)
        if not frequency or interval_score < 0.45:
            continue

        amounts = [float(t.amount) for t in dedup_dates]
        mean_amt = sum(amounts) / len(amounts)
        if mean_amt <= 0:
            continue
        variance = sum((a - mean_amt) ** 2 for a in amounts) / len(amounts)
        cv = math.sqrt(variance) / mean_amt  # Coefficient of variation

        # Determine dominant category
        cat_counts: Dict[str, int] = {}
        for t in dedup_dates:
            cat_counts[t.category] = cat_counts.get(t.category, 0) + 1
        dominant_cat = max(cat_counts, key=cat_counts.get)

        # Tighten amount consistency threshold for retail/food to avoid false positives
        max_cv = 0.08 if dominant_cat in non_sub_categories else 0.22
        if cv > max_cv:
            continue
        if dominant_cat in non_sub_categories and len(dedup_dates) < 3:
            continue

        amount_score = max(0.0, min(1.0, 1.0 - cv * 2.5))
        occurrence_bonus = min(0.15, (len(dedup_dates) - 2) * 0.05)
        confidence = round(min(0.99, 0.45 * interval_score + 0.40 * amount_score + occurrence_bonus + 0.05), 2)
        if confidence < 0.55:
            continue

        latest = dedup_dates[-1]
        latest_amount = round(float(latest.amount), 2)
        next_date = advance_date(latest.txn_date, frequency)
        annual_cost = compute_annual_cost(latest_amount, frequency)
        cluster_key = _merchant_cluster_key(latest.merchant)

        for t in dedup_dates:
            recurring_txn_ids.add(t.id)

        existing = existing_by_key.get(cluster_key)
        if existing:
            # Never override manual/cancelled/paused status decisions
            existing.occurrence_count = len(dedup_dates)
            existing.confidence = max(existing.confidence, confidence) if existing.origin == "manual" else confidence
            if existing.last_payment_date is None or latest.txn_date >= existing.last_payment_date:
                existing.last_payment_date = latest.txn_date
                if existing.origin == "detected" and existing.status == "active":
                    existing.amount = latest_amount
                    existing.frequency = frequency
                    existing.annual_cost = annual_cost
                    existing.next_payment_date = next_date
            detected_results.append(existing)
        elif persist:
            sub = Subscription(
                user_id=user_id,
                name=latest.merchant,
                merchant=latest.merchant,
                amount=latest_amount,
                frequency=frequency,
                last_payment_date=latest.txn_date,
                next_payment_date=next_date,
                annual_cost=annual_cost,
                category=dominant_cat if dominant_cat != "Other" else "Subscriptions",
                origin="detected",
                is_confirmed=False,
                status="active",
                confidence=confidence,
                occurrence_count=len(dedup_dates),
                is_demo=all(t.is_demo for t in dedup_dates),
            )
            db.add(sub)
            existing_by_key[cluster_key] = sub
            detected_results.append(sub)

    if persist:
        for txn in txns:
            should_flag = txn.id in recurring_txn_ids
            if txn.is_recurring != should_flag:
                txn.is_recurring = should_flag
        db.commit()
        for sub in detected_results:
            db.refresh(sub)

    return detected_results
