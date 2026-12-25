"""Clearly labelled Demo Mode dataset generator for SpendWise AI.

Only triggered explicitly by the user (e.g., from Settings or Dashboard empty state).
Every generated record is marked `is_demo=True` so users can remove demo data
cleanly at any time without affecting real imported bank statements.
"""

from __future__ import annotations

import calendar
import random
from datetime import date

from sqlalchemy.orm import Session

from app.models import Budget, SavingsGoal, Subscription, Transaction, User
from app.services.categorizer import CategorizationEngine
from app.services.csv_parser import compute_fingerprint
from app.services.ml_engine import run_anomaly_detection
from app.services.subscription_detector import detect_subscriptions_for_user


def _shift_month(base: date, offset: int) -> tuple[int, int]:
    total = base.year * 12 + (base.month - 1) + offset
    return total // 12, (total % 12) + 1


def _safe_date(year: int, month: int, day: int) -> date:
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, max_day))


def load_demo_data_for_user(db: Session, user: User) -> dict:
    """Populate 6 months of realistic Indian personal finance demo records."""
    if user.is_demo_data_loaded:
        return {"loaded": False, "message": "Demo data is already loaded for this account."}

    rng = random.Random(42)
    today = date.today()
    categorizer = CategorizationEngine.for_user(db, user.id, enable_ml=False)

    created_txns = 0
    for offset in range(-5, 1):
        y, m = _shift_month(today, offset)
        cap_day = today.day if offset == 0 else calendar.monthrange(y, m)[1]

        monthly_entries = [
            (1, "NEFT CR-INFOSYS TECHNOLOGIES-SALARY", "Infosys Salary", 92000.0, "credit", "Other"),
            (2, "UPI/LANDLORD/HOUSE RENT PAYMENT/OKHDFCBANK", "Landlord Rent", 22000.0, "debit", "Rent"),
            (3, "ACH DR/ZERODHA COIN/MUTUAL FUND SIP", "Zerodha SIP", 15000.0, "debit", "Investments"),
            (5, "UPI/NETFLIX.COM/SUBSCRIPTION/HDFCBANK", "Netflix", 649.0, "debit", "Subscriptions"),
            (7, "UPI/SPOTIFY INDIA/PREMIUM PLAN/OKICICI", "Spotify India", 119.0, "debit", "Subscriptions"),
            (9, "UPI/AIRTEL FIBER/BROADBAND BILL/PAYTM", "Airtel Fiber", 1179.0, "debit", "Utilities"),
            (12, "UPI/BESCOM/ELECTRICITY BILL/BBPS", "BESCOM Electricity", round(rng.uniform(1450, 2150), 2), "debit", "Utilities"),
            (14, "UPI/YOUTUBE PREMIUM/GOOGLE/OKAXIS", "YouTube Premium", 149.0, "debit", "Subscriptions"),
            (16, "UPI/BLINKIT/GROCERY ORDER/YBL", "Blinkit", round(rng.uniform(850, 1600), 2), "debit", "Food & Dining"),
            (18, "UPI/SWIGGY/FOOD DELIVERY/OKICICI", "Swiggy", round(rng.uniform(420, 980), 2), "debit", "Food & Dining"),
            (19, "UPI/AMAZON PRIME/MEMBERSHIP/ICICI", "Amazon Prime", 299.0, "debit", "Subscriptions"),
            (21, "UPI/ZOMATO/DINNER ORDER/PAYTM", "Zomato", round(rng.uniform(550, 1250), 2), "debit", "Food & Dining"),
            (22, "UPI/UBER INDIA/CAB RIDE/OKAXIS", "Uber India", round(rng.uniform(280, 680), 2), "debit", "Transportation"),
            (24, "POS/INDIAN OIL/PETROL PUMP", "Indian Oil", round(rng.uniform(1800, 2900), 2), "debit", "Transportation"),
            (25, "UPI/BOOKMYSHOW/PVR MOVIE TICKETS/YBL", "BookMyShow", round(rng.uniform(480, 960), 2), "debit", "Entertainment"),
            (26, "UPI/APOLLO PHARMACY/MEDICINES/OKHDFCBANK", "Apollo Pharmacy", round(rng.uniform(350, 920), 2), "debit", "Healthcare"),
            (27, "UPI/MYNTRA/APPAREL ORDER/PAYTM", "Myntra", round(rng.uniform(1200, 3200), 2), "debit", "Shopping"),
        ]

        # Occasional bonus/freelance credit & shopping spike
        if offset == -2:
            monthly_entries.append((15, "IMPS CR/CONSULTING FEE/FREELANCE PROJECT", "Freelance Client", 18500.0, "credit", "Other"))
            monthly_entries.append((20, "POS/CROMA ELECTRONICS/LAPTOP ACCESSORY", "Croma Electronics", 18999.0, "debit", "Shopping"))
        if offset == -1:
            monthly_entries.append((11, "UPI/INDIGO AIRLINES/FLIGHT BOOKING/HDFC", "IndiGo Airlines", 8450.0, "debit", "Travel"))
        if offset == 0:
            monthly_entries.append((10, "UPI/BLUE TOKAI COFFEE/CAFE/OKICICI", "Blue Tokai", 540.0, "debit", "Food & Dining"))
            # Add one realistic high spend outlier so anomaly detection shines on demo accounts
            if cap_day >= 13:
                monthly_entries.append((13, "UPI/SWIGGY INSTAMART/LARGE PARTY CATERING", "Swiggy", 7850.0, "debit", "Food & Dining"))

        for day, raw_desc, merchant, amt, ttype, _hint in monthly_entries:
            if day > cap_day:
                continue
            dt = _safe_date(y, m, day)
            cat, src, conf, _ = categorizer.categorize(merchant, raw_desc, ttype)
            fp = compute_fingerprint(dt, amt, ttype, merchant, f"DEMO-{y}{m:02d}-{day}-{merchant[:6]}", raw_desc)
            db.add(
                Transaction(
                    user_id=user.id,
                    txn_date=dt,
                    raw_description=raw_desc,
                    clean_description=raw_desc,
                    merchant=merchant,
                    amount=amt,
                    txn_type=ttype,
                    reference_no=f"DEMO{y}{m:02d}{day:02d}{created_txns}",
                    category=cat,
                    category_source=src,
                    category_confidence=conf,
                    is_demo=True,
                    fingerprint=fp,
                )
            )
            created_txns += 1

    # Budgets for current month
    curr_month = today.strftime("%Y-%m")
    demo_budgets = [
        ("TOTAL", 65000.0, 80, "Monthly overall spending target"),
        ("Food & Dining", 8000.0, 80, "Groceries, delivery, and dining out"),
        ("Shopping", 5000.0, 75, "Discretionary retail purchases"),
        ("Transportation", 4500.0, 80, "Cabs and fuel"),
        ("Entertainment", 2000.0, 80, "Movies & events"),
    ]
    for cat, limit_amt, thresh, notes in demo_budgets:
        exists = db.query(Budget).filter(Budget.user_id == user.id, Budget.month == curr_month, Budget.category == cat).first()
        if not exists:
            db.add(
                Budget(
                    user_id=user.id,
                    month=curr_month,
                    category=cat,
                    limit_amount=limit_amt,
                    alert_threshold=thresh,
                    notes=notes,
                )
            )

    # Savings goals
    demo_goals = [
        ("Emergency Fund (6 Months)", 300000.0, 145000.0, 15000.0, _safe_date(today.year + 1, 6, 30), "Safety Net"),
        ("Goa & Ladakh Travel Fund", 80000.0, 32000.0, 6000.0, _safe_date(today.year + 1, 3, 15), "Travel"),
        ("MacBook Upgrade", 150000.0, 48000.0, 8500.0, _safe_date(today.year + 1, 10, 1), "Electronics"),
    ]
    for title, target, current, m_target, tdate, gcat in demo_goals:
        db.add(
            SavingsGoal(
                user_id=user.id,
                title=title,
                target_amount=target,
                current_amount=current,
                monthly_target=m_target,
                target_date=tdate,
                category=gcat,
                status="active",
                is_demo=True,
            )
        )

    user.is_demo_data_loaded = True
    if not user.monthly_income_target:
        user.monthly_income_target = 92000.0
    db.commit()

    detect_subscriptions_for_user(db, user.id, persist=True)
    run_anomaly_detection(db, user.id)

    return {"loaded": True, "transactions_created": created_txns}


def clear_demo_data_for_user(db: Session, user: User) -> dict:
    """Delete only records tagged `is_demo=True`, preserving real user data."""
    t_del = db.query(Transaction).filter(Transaction.user_id == user.id, Transaction.is_demo.is_(True)).delete()
    s_del = db.query(Subscription).filter(Subscription.user_id == user.id, Subscription.is_demo.is_(True)).delete()
    g_del = db.query(SavingsGoal).filter(SavingsGoal.user_id == user.id, SavingsGoal.is_demo.is_(True)).delete()
    user.is_demo_data_loaded = False
    db.commit()
    return {
        "transactions_removed": t_del,
        "subscriptions_removed": s_del,
        "savings_goals_removed": g_del,
    }
