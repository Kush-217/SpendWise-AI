"""Pandas/NumPy financial analytics and dashboard aggregation engine.

All metrics are computed strictly from stored database records.
Zero hardcoded dashboard statistics.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.constants import CATEGORY_COLOR_MAP
from app.models import Budget, SavingsGoal, Subscription, Transaction


def month_bounds(month_str: str) -> Tuple[date, date]:
    year, month = int(month_str[:4]), int(month_str[5:7])
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def previous_month_str(month_str: str) -> str:
    year, month = int(month_str[:4]), int(month_str[5:7])
    if month == 1:
        return f"{year - 1}-12"
    return f"{year}-{month - 1:02d}"


def resolve_default_period(db: Session, user_id: str) -> Tuple[date, date, str]:
    """Choose the latest month containing transactions, or current calendar month."""
    latest = (
        db.query(Transaction.txn_date)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.txn_date.desc())
        .first()
    )
    ref = latest[0] if latest else date.today()
    month_str = ref.strftime("%Y-%m")
    start, end = month_bounds(month_str)
    return start, end, month_str


def transactions_to_df(transactions: List[Transaction]) -> pd.DataFrame:
    if not transactions:
        return pd.DataFrame(
            columns=[
                "id", "txn_date", "month", "merchant", "category",
                "amount", "txn_type", "is_recurring", "is_anomaly",
                "anomaly_dismissed", "clean_description",
            ]
        )
    rows = [
        {
            "id": t.id,
            "txn_date": pd.Timestamp(t.txn_date),
            "month": t.txn_date.strftime("%Y-%m"),
            "merchant": t.merchant,
            "category": t.category,
            "amount": float(t.amount),
            "txn_type": t.txn_type,
            "is_recurring": bool(t.is_recurring),
            "is_anomaly": bool(t.is_anomaly),
            "anomaly_dismissed": bool(t.anomaly_dismissed),
            "clean_description": t.clean_description,
        }
        for t in transactions
    ]
    return pd.DataFrame(rows)


def compute_budget_statuses(db: Session, user_id: str, month_str: str) -> List[Dict[str, Any]]:
    start, end = month_bounds(month_str)
    budgets = (
        db.query(Budget)
        .filter(Budget.user_id == user_id, Budget.month == month_str)
        .order_by(Budget.category.asc())
        .all()
    )
    if not budgets:
        return []

    txns = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.txn_type == "debit",
            Transaction.txn_date >= start,
            Transaction.txn_date <= end,
        )
        .all()
    )
    total_spent = sum(float(t.amount) for t in txns)
    by_cat: Dict[str, float] = {}
    for t in txns:
        by_cat[t.category] = by_cat.get(t.category, 0.0) + float(t.amount)

    today = date.today()
    days_in_month = (end - start).days + 1
    if start <= today <= end:
        days_elapsed = max(1, (today - start).days + 1)
    elif today > end:
        days_elapsed = days_in_month
    else:
        days_elapsed = 1

    results: List[Dict[str, Any]] = []
    for b in budgets:
        limit_amt = float(b.limit_amount)
        spent = total_spent if b.category == "TOTAL" else by_cat.get(b.category, 0.0)
        remaining = round(limit_amt - spent, 2)
        util_pct = round((spent / limit_amt) * 100, 1) if limit_amt > 0 else 0.0
        projected = round((spent / days_elapsed) * days_in_month, 2) if start <= today <= end else round(spent, 2)
        projected_exceed = projected > limit_amt
        if spent > limit_amt:
            alert_level = "exceeded"
        elif util_pct >= b.alert_threshold or projected_exceed:
            alert_level = "warning"
        else:
            alert_level = "ok"

        results.append(
            {
                "id": b.id,
                "month": b.month,
                "category": b.category,
                "limit_amount": round(limit_amt, 2),
                "spent_amount": round(spent, 2),
                "remaining_amount": remaining,
                "utilization_pct": util_pct,
                "projected_spend": projected,
                "projected_exceed": projected_exceed,
                "alert_level": alert_level,
                "alert_threshold": b.alert_threshold,
                "notes": b.notes,
            }
        )
    # Put TOTAL budget first
    results.sort(key=lambda r: (0 if r["category"] == "TOTAL" else 1, -r["utilization_pct"]))
    return results


def build_dashboard_summary(
    db: Session,
    user_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    month: Optional[str] = None,
    search: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute complete real-time dashboard statistics for the requested range."""
    if month and not (start_date and end_date):
        start_date, end_date = month_bounds(month)
        active_month = month
    elif start_date and end_date:
        active_month = end_date.strftime("%Y-%m")
    else:
        start_date, end_date, active_month = resolve_default_period(db, user_id)

    all_txns = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.txn_date.desc(), Transaction.created_at.desc())
        .all()
    )
    df_all = transactions_to_df(all_txns)

    # All-time balance (real net cash flow from stored transactions)
    total_credits_all = float(df_all.loc[df_all["txn_type"] == "credit", "amount"].sum()) if not df_all.empty else 0.0
    total_debits_all = float(df_all.loc[df_all["txn_type"] == "debit", "amount"].sum()) if not df_all.empty else 0.0
    total_balance = round(total_credits_all - total_debits_all, 2)

    latest_stmt_bal_txn = next((t for t in all_txns if t.balance_after is not None), None)
    latest_statement_balance = float(latest_stmt_bal_txn.balance_after) if latest_stmt_bal_txn else None

    # Period filtering
    period_txns = [t for t in all_txns if start_date <= t.txn_date <= end_date]
    if search and search.strip():
        q = search.strip().lower()
        period_txns = [
            t for t in period_txns
            if q in t.merchant.lower() or q in t.clean_description.lower() or q in t.category.lower()
        ]
    df_period = transactions_to_df(period_txns)

    income = round(float(df_period.loc[df_period["txn_type"] == "credit", "amount"].sum()), 2) if not df_period.empty else 0.0
    expenses = round(float(df_period.loc[df_period["txn_type"] == "debit", "amount"].sum()), 2) if not df_period.empty else 0.0
    savings = round(income - expenses, 2)
    savings_pct = round((savings / income) * 100, 1) if income > 0 else 0.0

    # Previous period comparison (same length immediately preceding)
    period_days = max(1, (end_date - start_date).days + 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=period_days - 1)
    prev_txns = [t for t in all_txns if prev_start <= t.txn_date <= prev_end]
    prev_income = round(sum(float(t.amount) for t in prev_txns if t.txn_type == "credit"), 2)
    prev_expenses = round(sum(float(t.amount) for t in prev_txns if t.txn_type == "debit"), 2)
    prev_savings = round(prev_income - prev_expenses, 2)

    def _pct_change(curr: float, prev: float) -> Optional[float]:
        if prev == 0:
            return None
        return round(((curr - prev) / abs(prev)) * 100, 1)

    # Expense breakdown by category
    category_breakdown: List[Dict[str, Any]] = []
    if not df_period.empty:
        debits = df_period[df_period["txn_type"] == "debit"]
        if not debits.empty:
            grouped = debits.groupby("category")["amount"].agg(["sum", "count"]).reset_index()
            grouped = grouped.sort_values("sum", ascending=False)
            for _, row in grouped.iterrows():
                amt = round(float(row["sum"]), 2)
                pct = round((amt / expenses) * 100, 1) if expenses > 0 else 0.0
                category_breakdown.append(
                    {
                        "category": str(row["category"]),
                        "amount": amt,
                        "count": int(row["count"]),
                        "percentage": pct,
                        "color": CATEGORY_COLOR_MAP.get(str(row["category"]), "#64748b"),
                    }
                )

    # Monthly trend (last 6 months up to active_month)
    monthly_trend: List[Dict[str, Any]] = []
    if not df_all.empty:
        pivot = df_all.groupby(["month", "txn_type"])["amount"].sum().unstack(fill_value=0.0)
        pivot = pivot.sort_index().tail(6)
        for m, row in pivot.iterrows():
            m_inc = round(float(row.get("credit", 0.0)), 2)
            m_exp = round(float(row.get("debit", 0.0)), 2)
            monthly_trend.append(
                {
                    "month": str(m),
                    "income": m_inc,
                    "expenses": m_exp,
                    "savings": round(m_inc - m_exp, 2),
                }
            )

    # Daily spending trend within selected range
    daily_trend: List[Dict[str, Any]] = []
    if not df_period.empty:
        daily = (
            df_period.groupby([df_period["txn_date"].dt.strftime("%Y-%m-%d"), "txn_type"])["amount"]
            .sum()
            .unstack(fill_value=0.0)
            .sort_index()
        )
        for d_str, row in daily.iterrows():
            daily_trend.append(
                {
                    "date": str(d_str),
                    "income": round(float(row.get("credit", 0.0)), 2),
                    "expenses": round(float(row.get("debit", 0.0)), 2),
                }
            )

    # Active subscriptions burden
    active_subs = (
        db.query(Subscription)
        .filter(Subscription.user_id == user_id, Subscription.status == "active")
        .all()
    )
    annual_sub_cost = round(sum(float(s.annual_cost) for s in active_subs), 2)
    monthly_sub_cost = round(annual_sub_cost / 12.0, 2)

    # Budget utilization
    budgets = compute_budget_statuses(db, user_id, active_month)
    total_budget = next((b for b in budgets if b["category"] == "TOTAL"), None)

    # Savings goals summary
    goals = db.query(SavingsGoal).filter(SavingsGoal.user_id == user_id).all()
    total_goal_saved = round(sum(float(g.current_amount) for g in goals), 2)
    total_goal_target = round(sum(float(g.target_amount) for g in goals), 2)

    # Active anomaly count
    anomaly_count = sum(1 for t in all_txns if t.is_anomaly and not t.anomaly_dismissed)

    # Daily average
    effective_days = period_days
    today = date.today()
    if start_date <= today <= end_date:
        effective_days = max(1, (today - start_date).days + 1)
    daily_avg_spend = round(expenses / effective_days, 2) if effective_days > 0 else 0.0

    # Top merchants
    top_merchants: List[Dict[str, Any]] = []
    if not df_period.empty:
        debits = df_period[df_period["txn_type"] == "debit"]
        if not debits.empty:
            mg = debits.groupby("merchant")["amount"].agg(["sum", "count"]).reset_index()
            mg = mg.sort_values("sum", ascending=False).head(6)
            top_merchants = [
                {
                    "merchant": str(r["merchant"]),
                    "amount": round(float(r["sum"]), 2),
                    "count": int(r["count"]),
                }
                for _, r in mg.iterrows()
            ]

    recent = [
        {
            "id": t.id,
            "txn_date": t.txn_date.isoformat(),
            "merchant": t.merchant,
            "clean_description": t.clean_description,
            "category": t.category,
            "amount": float(t.amount),
            "txn_type": t.txn_type,
            "is_recurring": t.is_recurring,
            "is_anomaly": t.is_anomaly and not t.anomaly_dismissed,
            "is_demo": t.is_demo,
        }
        for t in period_txns[:8]
    ]

    # Available months dropdown helper
    available_months = sorted(df_all["month"].unique().tolist(), reverse=True) if not df_all.empty else [active_month]
    if active_month not in available_months:
        available_months.insert(0, active_month)

    has_demo = any(t.is_demo for t in all_txns)

    return {
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "month": active_month,
            "prev_start_date": prev_start.isoformat(),
            "prev_end_date": prev_end.isoformat(),
            "available_months": available_months,
        },
        "summary": {
            "total_balance": total_balance,
            "latest_statement_balance": latest_statement_balance,
            "monthly_income": income,
            "monthly_expenses": expenses,
            "monthly_savings": savings,
            "savings_percentage": savings_pct,
            "daily_average_spend": daily_avg_spend,
            "transaction_count": len(period_txns),
            "total_transaction_count": len(all_txns),
            "subscription_monthly_cost": monthly_sub_cost,
            "subscription_annual_cost": annual_sub_cost,
            "active_subscription_count": len(active_subs),
            "budget_total_limit": total_budget["limit_amount"] if total_budget else None,
            "budget_utilization_pct": total_budget["utilization_pct"] if total_budget else None,
            "anomaly_count": anomaly_count,
            "savings_goals_saved": total_goal_saved,
            "savings_goals_target": total_goal_target,
            "has_demo_data": has_demo,
        },
        "comparison": {
            "previous_income": prev_income,
            "previous_expenses": prev_expenses,
            "previous_savings": prev_savings,
            "income_change_pct": _pct_change(income, prev_income),
            "expense_change_pct": _pct_change(expenses, prev_expenses),
            "savings_change_pct": _pct_change(savings, prev_savings),
        },
        "spending_trend": monthly_trend,
        "daily_trend": daily_trend,
        "expense_breakdown": category_breakdown,
        "top_categories": category_breakdown[:5],
        "top_merchants": top_merchants,
        "budget_statuses": budgets[:6],
        "recent_transactions": recent,
    }


def build_financial_insights(db: Session, user_id: str, month: Optional[str] = None) -> Dict[str, Any]:
    """Generate genuine statistical financial insights from stored user data."""
    if month:
        start, end = month_bounds(month)
        active_month = month
    else:
        start, end, active_month = resolve_default_period(db, user_id)

    dash = build_dashboard_summary(db, user_id, start_date=start, end_date=end, month=active_month)
    summary = dash["summary"]
    comp = dash["comparison"]
    breakdown = dash["expense_breakdown"]

    insights: List[Dict[str, Any]] = []

    if summary["total_transaction_count"] == 0:
        return {
            "month": active_month,
            "insights": [],
            "metrics": {
                "highest_category": None,
                "daily_average_spend": 0.0,
                "expense_change_pct": None,
                "savings_rate": 0.0,
                "recurring_burden_pct": 0.0,
            },
        }

    highest_cat = breakdown[0] if breakdown else None
    recurring_burden_pct = (
        round((summary["subscription_monthly_cost"] / summary["monthly_expenses"]) * 100, 1)
        if summary["monthly_expenses"] > 0
        else 0.0
    )

    if highest_cat:
        insights.append(
            {
                "type": "category",
                "severity": "info" if highest_cat["percentage"] < 40 else "warning",
                "title": f"Top category: {highest_cat['category']}",
                "description": f"{highest_cat['category']} accounts for {highest_cat['percentage']}% of expenses ({highest_cat['count']} transactions).",
                "value": highest_cat["amount"],
            }
        )

    if comp["expense_change_pct"] is not None:
        delta = comp["expense_change_pct"]
        insights.append(
            {
                "type": "trend",
                "severity": "warning" if delta > 15 else ("positive" if delta < -5 else "info"),
                "title": f"Spending {'up' if delta > 0 else 'down'} {abs(delta)}% vs prior period",
                "description": f"Current spending is compared directly against the preceding {max(1, (end - start).days + 1)}-day window.",
                "value": delta,
            }
        )

    if summary["monthly_income"] > 0:
        sr = summary["savings_percentage"]
        insights.append(
            {
                "type": "savings",
                "severity": "positive" if sr >= 20 else ("warning" if sr < 10 else "info"),
                "title": f"Savings rate is {sr}%",
                "description": (
                    "Strong buffer above the 20% benchmark."
                    if sr >= 20
                    else "Below the 20% target; review top discretionary categories for quick wins."
                ),
                "value": sr,
            }
        )

    if summary["active_subscription_count"] > 0:
        insights.append(
            {
                "type": "subscriptions",
                "severity": "warning" if recurring_burden_pct > 20 else "info",
                "title": f"Recurring commitment: {summary['active_subscription_count']} active subscriptions",
                "description": f"Estimated monthly recurring burden is {recurring_burden_pct}% of current spending.",
                "value": summary["subscription_monthly_cost"],
            }
        )

    # Budget alerts
    for b in dash["budget_statuses"]:
        if b["alert_level"] == "exceeded":
            insights.append(
                {
                    "type": "budget",
                    "severity": "danger",
                    "title": f"Budget exceeded: {b['category']}",
                    "description": f"Spending reached {b['utilization_pct']}% of the limit for {active_month}.",
                    "value": b["spent_amount"],
                }
            )
        elif b["alert_level"] == "warning":
            insights.append(
                {
                    "type": "budget",
                    "severity": "warning",
                    "title": f"Budget alert: {b['category']}",
                    "description": f"At {b['utilization_pct']}% used (projected {b['projected_spend']:.0f} by month end).",
                    "value": b["projected_spend"],
                }
            )

    if summary["anomaly_count"] > 0:
        insights.append(
            {
                "type": "anomaly",
                "severity": "warning",
                "title": f"{summary['anomaly_count']} unusual transaction(s) flagged",
                "description": "Review flagged entries in Expense Analytics and dismiss false positives.",
                "value": summary["anomaly_count"],
            }
        )

    # Weekend vs weekday spending check
    period_debits = [t for t in db.query(Transaction).filter(
        Transaction.user_id == user_id,
        Transaction.txn_type == "debit",
        Transaction.txn_date >= start,
        Transaction.txn_date <= end,
    ).all()]
    if len(period_debits) >= 6:
        wknd = [float(t.amount) for t in period_debits if t.txn_date.weekday() >= 5]
        wkdy = [float(t.amount) for t in period_debits if t.txn_date.weekday() < 5]
        if wknd and wkdy:
            avg_wknd = float(np.mean(wknd))
            avg_wkdy = float(np.mean(wkdy))
            if avg_wknd > avg_wkdy * 1.35:
                insights.append(
                    {
                        "type": "behavior",
                        "severity": "info",
                        "title": "Higher weekend ticket size",
                        "description": f"Average weekend transaction is {((avg_wknd / avg_wkdy) - 1) * 100:.0f}% larger than weekday transactions.",
                        "value": round(avg_wknd, 2),
                    }
                )

    return {
        "month": active_month,
        "insights": insights,
        "metrics": {
            "highest_category": highest_cat,
            "daily_average_spend": summary["daily_average_spend"],
            "expense_change_pct": comp["expense_change_pct"],
            "savings_rate": summary["savings_percentage"],
            "recurring_burden_pct": recurring_burden_pct,
        },
    }
