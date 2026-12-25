"""Data Science & ML engine: spending prediction and anomaly detection.

Spending Prediction:
- Fits scikit-learn Ridge regression over historical monthly expenses when
  >= 3 months are available, producing an estimate + 80% uncertainty range.
- Transparently falls back to weighted average / run-rate when history is sparse.
- Never presents forecasts as guaranteed financial outcomes.

Anomaly Detection:
- Combines robust category-level Modified Z-Score (MAD) with scikit-learn
  IsolationForest (when >= 12 debit transactions exist).
- Explains clearly why each transaction was flagged.
- Respects user dismissals (`anomaly_dismissed=True`).
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.models import Transaction


def _next_month_str(month_str: str) -> str:
    y, m = int(month_str[:4]), int(month_str[5:7])
    if m == 12:
        return f"{y + 1}-01"
    return f"{y}-{m + 1:02d}"


def predict_next_month_spending(db: Session, user_id: str) -> Dict[str, Any]:
    """Predict next month's expenditure with uncertainty bounds and honest caveats."""
    debits = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id, Transaction.txn_type == "debit")
        .order_by(Transaction.txn_date.asc())
        .all()
    )

    disclaimer = (
        "Estimates are statistical projections derived from past transactions "
        "and are not guaranteed financial outcomes."
    )

    if not debits:
        return {
            "target_month": _next_month_str(date.today().strftime("%Y-%m")),
            "predicted_spend": 0.0,
            "lower_bound": 0.0,
            "upper_bound": 0.0,
            "confidence_label": "insufficient_data",
            "confidence_score": 0.0,
            "method": "none",
            "months_analyzed": 0,
            "history": [],
            "disclaimer": "Import or add transactions to enable spending forecasts.",
        }

    rows = [{"month": t.txn_date.strftime("%Y-%m"), "amount": float(t.amount)} for t in debits]
    df = pd.DataFrame(rows)
    monthly = df.groupby("month")["amount"].sum().sort_index()
    months = monthly.index.tolist()
    values = monthly.values.astype(float)

    history = [{"month": m, "actual_spend": round(float(v), 2)} for m, v in zip(months, values)]
    target_month = _next_month_str(months[-1])
    n = len(values)

    if n == 1:
        est = float(values[0])
        spread = est * 0.25
        return {
            "target_month": target_month,
            "predicted_spend": round(est, 2),
            "lower_bound": round(max(0.0, est - spread), 2),
            "upper_bound": round(est + spread, 2),
            "confidence_label": "low",
            "confidence_score": 0.35,
            "method": "single_month_baseline",
            "months_analyzed": 1,
            "history": history,
            "disclaimer": "Only 1 month of history is available; wide uncertainty band applied. " + disclaimer,
        }

    if n == 2:
        est = float(0.4 * values[0] + 0.6 * values[1])
        spread = max(abs(values[1] - values[0]) * 0.6, est * 0.18)
        return {
            "target_month": target_month,
            "predicted_spend": round(est, 2),
            "lower_bound": round(max(0.0, est - spread), 2),
            "upper_bound": round(est + spread, 2),
            "confidence_label": "low",
            "confidence_score": 0.48,
            "method": "weighted_moving_average",
            "months_analyzed": 2,
            "history": history,
            "disclaimer": "Only 2 months of history available; using weighted moving average fallback. " + disclaimer,
        }

    # >= 3 months: fit scikit-learn Ridge regression with trend index + EWMA blend
    try:
        from sklearn.linear_model import Ridge

        # Use true calendar month indices so missing months are NOT compressed together
        month_ordinals = np.array(
            [int(m[:4]) * 12 + int(m[5:7]) for m in months],
            dtype=float,
        )
        x = (month_ordinals - month_ordinals[0]).reshape(-1, 1)
        next_x = float(month_ordinals[-1] - month_ordinals[0] + 1)
        model = Ridge(alpha=1.0)
        model.fit(x, values)
        fitted = model.predict(x)
        residuals = values - fitted
        resid_std = float(np.std(residuals, ddof=1)) if n > 2 else float(np.std(values))

        ridge_pred = float(model.predict(np.array([[next_x]]))[0])
        ewma_pred = float(pd.Series(values).ewm(span=min(4, n), adjust=False).mean().iloc[-1])

        # Blend trend regression with exponentially weighted level and guard against runaway slopes
        raw_blended = max(0.0, 0.55 * ridge_pred + 0.45 * ewma_pred)
        max_reasonable = float(np.max(values)) * 2.5 if float(np.max(values)) > 0 else raw_blended
        blended = min(raw_blended, max_reasonable)
        # 80% approximate interval (~1.28 sigma, floored at 8% of estimate)
        half_band = max(1.28 * resid_std, blended * 0.08)

        # Confidence scales with sample size and stability (lower CV -> higher confidence)
        mean_val = float(np.mean(values))
        cv = (resid_std / mean_val) if mean_val > 0 else 1.0
        sample_factor = min(1.0, n / 8.0)
        stability_factor = max(0.2, min(1.0, 1.0 - cv * 0.8))
        conf_score = round(max(0.3, min(0.9, 0.45 * sample_factor + 0.55 * stability_factor)), 2)

        if conf_score >= 0.72:
            conf_label = "high"
        elif conf_score >= 0.52:
            conf_label = "medium"
        else:
            conf_label = "low"

        # Category-level forecast breakdown (weighted avg of last 3 months)
        last3_months = set(months[-3:])
        cat_rows = [
            {"month": t.txn_date.strftime("%Y-%m"), "category": t.category, "amount": float(t.amount)}
            for t in debits
            if t.txn_date.strftime("%Y-%m") in last3_months
        ]
        cat_forecasts: List[Dict[str, Any]] = []
        if cat_rows:
            cdf = pd.DataFrame(cat_rows)
            ct = cdf.groupby("category")["amount"].sum() / len(last3_months)
            ct = ct.sort_values(ascending=False).head(6)
            cat_forecasts = [
                {"category": str(cat), "estimated_spend": round(float(val), 2)}
                for cat, val in ct.items()
            ]

        return {
            "target_month": target_month,
            "predicted_spend": round(blended, 2),
            "lower_bound": round(max(0.0, blended - half_band), 2),
            "upper_bound": round(blended + half_band, 2),
            "confidence_label": conf_label,
            "confidence_score": conf_score,
            "method": "ridge_regression_ewma_blend",
            "months_analyzed": n,
            "history": history,
            "category_forecasts": cat_forecasts,
            "disclaimer": disclaimer,
        }
    except Exception:
        est = float(np.mean(values[-3:]))
        spread = max(float(np.std(values[-3:])), est * 0.15)
        return {
            "target_month": target_month,
            "predicted_spend": round(est, 2),
            "lower_bound": round(max(0.0, est - spread), 2),
            "upper_bound": round(est + spread, 2),
            "confidence_label": "medium",
            "confidence_score": 0.55,
            "method": "rolling_mean_fallback",
            "months_analyzed": n,
            "history": history,
            "disclaimer": disclaimer,
        }


def run_anomaly_detection(db: Session, user_id: str) -> List[Transaction]:
    """Run statistical + IsolationForest anomaly detection over user debit records.

    Updates `is_anomaly`, `anomaly_score`, and `anomaly_reason` in place while
    preserving rows previously dismissed by the user.
    """
    debits = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id, Transaction.txn_type == "debit")
        .order_by(Transaction.txn_date.asc())
        .all()
    )
    if len(debits) < 5:
        for t in debits:
            if not t.anomaly_dismissed:
                t.is_anomaly = False
                t.anomaly_score = None
                t.anomaly_reason = None
        db.commit()
        return []

    amounts = np.array([float(t.amount) for t in debits], dtype=float)
    global_median = float(np.median(amounts))
    global_mad = float(np.median(np.abs(amounts - global_median)))

    # Group amounts by category for relative spike detection
    by_cat: Dict[str, List[float]] = {}
    for t in debits:
        by_cat.setdefault(t.category, []).append(float(t.amount))

    # Optional IsolationForest pass when enough samples exist
    iso_flags: Dict[str, float] = {}
    if len(debits) >= 12:
        try:
            from sklearn.ensemble import IsolationForest

            cat_medians = {c: float(np.median(vals)) for c, vals in by_cat.items()}
            features = np.array(
                [
                    [
                        math.log1p(float(t.amount)),
                        float(t.amount) / max(cat_medians.get(t.category, 1.0), 1.0),
                        float(t.txn_date.weekday()),
                        float(t.txn_date.day),
                    ]
                    for t in debits
                ],
                dtype=float,
            )
            iso = IsolationForest(contamination=0.06, random_state=42, n_estimators=100)
            preds = iso.fit_predict(features)
            scores = iso.decision_function(features)
            for txn, pred, sc in zip(debits, preds, scores):
                if pred == -1:
                    iso_flags[txn.id] = float(sc)
        except Exception:
            iso_flags = {}

    flagged: List[Transaction] = []
    for t in debits:
        if t.anomaly_dismissed:
            continue

        amt = float(t.amount)
        reasons: List[str] = []
        score = 0.0

        # Skip routine high-value rent/investments from noise unless extreme
        cat_vals = by_cat.get(t.category, [])
        if len(cat_vals) >= 3:
            c_med = float(np.median(cat_vals))
            c_mad = float(np.median(np.abs(np.array(cat_vals) - c_med)))
            if c_mad > 0:
                mod_z = 0.6745 * (amt - c_med) / c_mad
                if mod_z >= 3.5 and amt > c_med * 2.2:
                    ratio = amt / max(c_med, 1.0)
                    reasons.append(
                        f"{ratio:.1f}x higher than your typical {t.category} spend (median {c_med:,.0f})."
                    )
                    score = max(score, min(1.0, mod_z / 6.0))
            elif c_med > 0 and amt > c_med * 2.8:
                ratio = amt / c_med
                reasons.append(
                    f"{ratio:.1f}x higher than your usual {t.category} amount ({c_med:,.0f})."
                )
                score = max(score, min(0.95, ratio / 5.0))

        # Global robust spike check (skip fixed Rent/Investments if consistent within category)
        if not reasons and t.category not in ("Rent", "Investments") and global_mad > 0:
            g_mod_z = 0.6745 * (amt - global_median) / global_mad
            if g_mod_z >= 4.5 and amt > global_median * 4.0:
                reasons.append(
                    f"Significantly larger than typical transactions ({amt / max(global_median, 1.0):.1f}x overall median)."
                )
                score = max(score, min(1.0, g_mod_z / 7.0))

        # IsolationForest reinforcement (only flag upward spikes, not tiny ₹10 coffees)
        if t.id in iso_flags and amt > global_median * 2.0 and t.category not in ("Rent", "Investments"):
            iso_sev = min(1.0, max(0.55, abs(iso_flags[t.id]) * 4.0))
            if not reasons:
                reasons.append(
                    "Unusual spending pattern detected by Isolation Forest (amount/timing differs from history)."
                )
            score = max(score, iso_sev)

        if reasons:
            t.is_anomaly = True
            t.anomaly_score = round(score, 2)
            t.anomaly_reason = " ".join(reasons)[:290]
            flagged.append(t)
        else:
            t.is_anomaly = False
            t.anomaly_score = None
            t.anomaly_reason = None

    db.commit()
    return sorted(flagged, key=lambda x: -(x.anomaly_score or 0.0))
