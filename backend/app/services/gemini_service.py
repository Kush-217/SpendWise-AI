"""Google Gemini AI financial assistant with privacy-safe context & local fallback.

Design principles:
- Only aggregated, database-derived summaries are passed to Gemini — never raw
  emails, phone numbers, account numbers, bank reference IDs, or API keys.
- Never executes payments, transfers, or cancels real-world subscriptions.
- When GEMINI_API_KEY is unset or unavailable, responds via a transparent local
  analytical engine using exact database numbers (labelled `provider="local"`).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from app.config import get_settings
from app.constants import SUPPORTED_CURRENCIES
from app.models import AIConversationHistory, Subscription, Transaction, User
from app.services.analytics_engine import build_dashboard_summary, month_bounds, resolve_default_period
from app.services.ml_engine import predict_next_month_spending

SUGGESTED_PROMPTS: List[str] = [
    "How much did I spend this month?",
    "Which category costs me the most?",
    "What subscriptions am I paying for?",
    "Compare this month with last month.",
    "Predict my next month's spending.",
    "Where can I reduce expenses?",
    "How much did I save?",
    "Show my biggest transactions.",
]


def _fmt_money(amount: float, currency: str) -> str:
    sym = SUPPORTED_CURRENCIES.get(currency, "₹")
    return f"{sym}{amount:,.2f}"


def _redact_sensitive_text(label: str, max_len: int = 80) -> str:
    """Mask emails/UPI VPAs, PAN-like tokens, and 6+ digit numeric runs before external AI calls."""
    text = label or ""
    text = re.sub(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+", "[REDACTED_ID]", text)
    text = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[REDACTED_ID]", text)
    text = re.sub(r"\d{6,}", "[REDACTED]", text)
    return text[:max_len]


def _redact_numeric_ids(label: str) -> str:
    """Backward-compatible helper delegating to _redact_sensitive_text."""
    return _redact_sensitive_text(label, max_len=80)


def build_sanitized_financial_context(db: Session, user: User) -> Dict[str, Any]:
    """Assemble privacy-minimized financial context from stored DB records.

    Includes aggregated monthly/category/budget/forecast metrics plus up to 20
    active subscriptions and 8 largest debits (date, redacted merchant, category,
    amount). Omits emails, names, phone numbers, raw bank narrations, reference
    numbers, user notes, and credentials.
    """
    start, end, active_month = resolve_default_period(db, user.id)
    dash = build_dashboard_summary(db, user.id, start_date=start, end_date=end, month=active_month)
    forecast = predict_next_month_spending(db, user.id)

    active_subs = (
        db.query(Subscription)
        .filter(Subscription.user_id == user.id, Subscription.status == "active")
        .order_by(Subscription.annual_cost.desc())
        .limit(20)
        .all()
    )

    biggest_txns = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user.id,
            Transaction.txn_type == "debit",
            Transaction.txn_date >= start,
            Transaction.txn_date <= end,
        )
        .order_by(Transaction.amount.desc())
        .limit(8)
        .all()
    )

    # Privacy-safe: omit reference_no, raw_description, email, phone, bank IDs
    return {
        "currency": user.currency,
        "active_month": active_month,
        "summary": dash["summary"],
        "comparison": dash["comparison"],
        "top_categories": dash["top_categories"],
        "expense_breakdown": dash["expense_breakdown"][:10],
        "budgets": [
            {
                "month": b["month"],
                "category": b["category"],
                "limit_amount": b["limit_amount"],
                "spent_amount": b["spent_amount"],
                "remaining_amount": b["remaining_amount"],
                "utilization_pct": b["utilization_pct"],
                "projected_spend": b["projected_spend"],
                "alert_level": b["alert_level"],
            }
            for b in dash["budget_statuses"][:8]
        ],
        "forecast": {
            "target_month": forecast["target_month"],
            "predicted_spend": forecast["predicted_spend"],
            "lower_bound": forecast["lower_bound"],
            "upper_bound": forecast["upper_bound"],
            "confidence_label": forecast["confidence_label"],
            "method": forecast["method"],
            "months_analyzed": forecast["months_analyzed"],
        },
        "active_subscriptions": [
            {
                "name": _redact_numeric_ids(s.name),
                "amount": float(s.amount),
                "frequency": s.frequency,
                "annual_cost": float(s.annual_cost),
                "origin": s.origin,
                "is_confirmed": s.is_confirmed,
                "next_payment_date": s.next_payment_date.isoformat() if s.next_payment_date else None,
            }
            for s in active_subs
        ],
        "biggest_transactions": [
            {
                "date": t.txn_date.isoformat(),
                "merchant": _redact_numeric_ids(t.merchant),
                "category": t.category,
                "amount": float(t.amount),
            }
            for t in biggest_txns
        ],
    }


def _answer_locally(question: str, ctx: Dict[str, Any]) -> str:
    """Deterministic, accurate fallback powered purely by DB-derived summaries."""
    q = question.lower().strip()
    cur = ctx["currency"]
    s = ctx["summary"]
    comp = ctx["comparison"]
    m = ctx["active_month"]
    cats = ctx["expense_breakdown"]
    subs = ctx["active_subscriptions"]
    fc = ctx["forecast"]
    big = ctx["biggest_transactions"]

    if s["total_transaction_count"] == 0:
        return (
            "You don't have any transactions stored yet, so there are no financial numbers to analyze. "
            "Upload a bank statement CSV on the **Bank CSV Import** page (or load clearly labelled demo data from **Settings**) "
            "and ask again!"
        )

    if any(k in q for k in ("subscription", "recurring", "paying for", "netflix", "spotify")):
        if not subs:
            return (
                "You currently have **0 active subscriptions** tracked. "
                "Go to **Subscriptions** and click **Run Auto-Detection** to scan recurring payments from your imported statements."
            )
        lines = [
            f"You have **{len(subs)} active subscription(s)** totaling **{_fmt_money(s['subscription_monthly_cost'], cur)}/month** "
            f"(**{_fmt_money(s['subscription_annual_cost'], cur)}/year**):"
        ]
        for sub in subs[:10]:
            tag = "Confirmed" if sub["is_confirmed"] else "Auto-detected"
            lines.append(
                f"- **{sub['name']}** — {_fmt_money(sub['amount'], cur)}/{sub['frequency']} "
                f"({_fmt_money(sub['annual_cost'], cur)}/yr) · *{tag}*"
            )
        lines.append("\n*Note: SpendWise AI never cancels real-world subscriptions automatically.*")
        return "\n".join(lines)

    if any(k in q for k in ("predict", "forecast", "next month", "projection", "future")):
        return (
            f"For **{fc['target_month']}**, projected spending is **{_fmt_money(fc['predicted_spend'], cur)}** "
            f"(estimated range: **{_fmt_money(fc['lower_bound'], cur)}** – **{_fmt_money(fc['upper_bound'], cur)}**).\n\n"
            f"- **Method:** `{fc['method']}` ({fc['months_analyzed']} month(s) analyzed)\n"
            f"- **Confidence:** {fc['confidence_label'].replace('_', ' ').title()}\n\n"
            "*This is a statistical estimate based on historical transactions, not a guaranteed outcome.*"
        )

    if any(k in q for k in ("compare", "last month", "previous", "vs", "difference")):
        inc_ch = comp["income_change_pct"]
        exp_ch = comp["expense_change_pct"]
        sav_ch = comp["savings_change_pct"]
        def _delta_text(val):
            if val is None:
                return "no prior-period baseline"
            direction = "up" if val > 0 else "down"
            return f"{direction} {abs(val):.1f}%"
        return (
            f"Comparing **{m}** against the previous period:\n\n"
            f"- **Income:** {_fmt_money(s['monthly_income'], cur)} vs {_fmt_money(comp['previous_income'], cur)} ({_delta_text(inc_ch)})\n"
            f"- **Expenses:** {_fmt_money(s['monthly_expenses'], cur)} vs {_fmt_money(comp['previous_expenses'], cur)} ({_delta_text(exp_ch)})\n"
            f"- **Savings:** {_fmt_money(s['monthly_savings'], cur)} vs {_fmt_money(comp['previous_savings'], cur)} ({_delta_text(sav_ch)})"
        )

    if any(k in q for k in ("biggest", "largest", "highest transaction", "expensive transaction", "top transaction")):
        if not big:
            return f"No debit transactions were found in **{m}**."
        lines = [f"Your largest debit transactions in **{m}**:"]
        for t in big[:6]:
            lines.append(
                f"- **{t['merchant']}** ({t['category']}) on {t['date']} — **{_fmt_money(t['amount'], cur)}**"
            )
        return "\n".join(lines)

    if any(k in q for k in ("reduce", "cut", "save more", "tips", "overspend", "lower")):
        discretionary = [c for c in cats if c["category"] not in ("Rent", "Investments", "Healthcare", "Education")]
        lines = [f"Based on your actual **{m}** spending, here are concrete areas to review:"]
        for c in discretionary[:3]:
            trim = c["amount"] * 0.15
            lines.append(
                f"- **{c['category']}** ({_fmt_money(c['amount'], cur)}, {c['percentage']}% of spend): "
                f"trimming 15% frees up **{_fmt_money(trim, cur)}/month**."
            )
        if subs:
            lines.append(
                f"- **Subscriptions** ({_fmt_money(s['subscription_monthly_cost'], cur)}/month): "
                "review unused plans before their next billing date."
            )
        if len(lines) == 1:
            lines.append("- Your expenses are mostly fixed essentials. Consider reviewing your savings goal targets.")
        return "\n".join(lines)

    if any(k in q for k in ("how much did i save", "my savings", "savings rate", "saved")):
        return (
            f"In **{m}**:\n\n"
            f"- **Income:** {_fmt_money(s['monthly_income'], cur)}\n"
            f"- **Expenses:** {_fmt_money(s['monthly_expenses'], cur)}\n"
            f"- **Net Savings:** **{_fmt_money(s['monthly_savings'], cur)}** (**{s['savings_percentage']:.1f}%** savings rate)\n"
            f"- **Tracked Savings Goals:** {_fmt_money(s['savings_goals_saved'], cur)} / {_fmt_money(s['savings_goals_target'], cur)}"
        )

    if any(k in q for k in ("category", "most", "breakdown", "where does my money")):
        if not cats:
            return f"No expenses recorded for **{m}**."
        top = cats[0]
        lines = [
            f"Your highest spending category in **{m}** is **{top['category']}** at **{_fmt_money(top['amount'], cur)}** ({top['percentage']}% of total expenses).\n",
            "Top breakdown:"
        ]
        for c in cats[:6]:
            lines.append(f"- **{c['category']}**: {_fmt_money(c['amount'], cur)} ({c['percentage']}%, {c['count']} txns)")
        return "\n".join(lines)

    # Default comprehensive snapshot (also handles "How much did I spend this month?")
    top_cat_line = (
        f"**{cats[0]['category']}** ({_fmt_money(cats[0]['amount'], cur)}, {cats[0]['percentage']}%)"
        if cats else "None yet"
    )
    return (
        f"Here is your verified financial snapshot for **{m}**:\n\n"
        f"- **Total Expenses:** **{_fmt_money(s['monthly_expenses'], cur)}** across {s['transaction_count']} transactions\n"
        f"- **Total Income:** {_fmt_money(s['monthly_income'], cur)}\n"
        f"- **Net Savings:** {_fmt_money(s['monthly_savings'], cur)} ({s['savings_percentage']:.1f}%)\n"
        f"- **Daily Average Spend:** {_fmt_money(s['daily_average_spend'], cur)}\n"
        f"- **Top Category:** {top_cat_line}\n"
        f"- **Active Subscriptions:** {_fmt_money(s['subscription_monthly_cost'], cur)}/month ({s['active_subscription_count']} active)"
    )


def _validate_ai_response(text: str, api_key: str) -> str:
    """Sanitize and bound Gemini output before storing or returning to the client."""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+", "", (text or "").strip())
    if api_key and api_key.strip() and api_key.strip() in cleaned:
        cleaned = cleaned.replace(api_key.strip(), "[REDACTED_KEY]")
    return cleaned[:8000]


def _classify_gemini_error(exc: Exception) -> str:
    """Return a concise, user-safe reason string without exposing API keys or tracebacks."""
    msg = str(exc).lower()
    if any(k in msg for k in ("api_key_invalid", "invalid api key", "api key not valid", "401", "unauthenticated")):
        return "The configured Gemini API key appears invalid. Verify GEMINI_API_KEY in your backend .env."
    if any(k in msg for k in ("429", "resource_exhausted", "quota", "rate limit")):
        return "Gemini API quota or rate limit reached (HTTP 429). Please retry later or check your Google AI Studio quota."
    if any(k in msg for k in ("404", "not found", "model is not found", "not supported", "deprecated")):
        return "The configured Gemini model is unavailable. Set GEMINI_MODEL=gemini-3.5-flash-lite in your backend .env."
    if any(k in msg for k in ("timeout", "timed out", "connection", "network", "dns", "ssl", "socket")):
        return "Network connection to Gemini API failed or timed out."
    return "Gemini API is temporarily unavailable."


def generate_assistant_reply(
    db: Session,
    user: User,
    question: str,
) -> Tuple[str, str, str | None]:
    """Generate an assistant response using Gemini API if configured, else local engine.

    Returns (reply_text, provider, model_used).
    """
    settings = get_settings()
    ctx = build_sanitized_financial_context(db, user)

    if settings.is_gemini_configured:
        try:
            from google import genai
            from google.genai import types
            import json

            recent_history = (
                db.query(AIConversationHistory)
                .filter(AIConversationHistory.user_id == user.id)
                .order_by(AIConversationHistory.created_at.desc())
                .limit(6)
                .all()
            )
            history_lines = [
                f"{msg.role.upper()}: {_redact_sensitive_text(msg.content, max_len=300)}"
                for msg in reversed(recent_history)
            ]

            system_instruction = (
                "You are SpendWise AI, a careful, concise personal finance assistant. "
                "STRICT RULES:\n"
                "1. Use ONLY the verified database summary JSON provided below. NEVER invent transactions, merchants, or numbers.\n"
                "2. Always format currency clearly matching the user's currency code.\n"
                "3. Clearly caveat spending predictions as statistical estimates, not guarantees.\n"
                "4. You cannot execute payments, transfer money, or cancel real-world subscriptions.\n"
                "5. Keep responses crisp, structured with bullet points, and directly actionable."
            )

            # Always end the prompt with the user's question (required by Gemini 3.5 Flash-Lite)
            safe_question = _redact_sensitive_text(question, max_len=1000)
            prompt = (
                f"VERIFIED_FINANCIAL_CONTEXT_JSON:\n{json.dumps(ctx, indent=2)}\n\n"
                + ("RECENT_CONVERSATION:\n" + "\n".join(history_lines) + "\n\n" if history_lines else "")
                + f"USER_QUESTION: {safe_question}"
            )

            # Omit custom temperature/top_p/top_k for Gemini 3.5 Flash-Lite (unsupported there)
            model_name = settings.gemini_model.strip() or "gemini-3.5-flash-lite"
            config_kwargs: Dict[str, Any] = {
                "system_instruction": system_instruction,
                "max_output_tokens": 700,
            }
            if "3.5-flash-lite" not in model_name.lower():
                config_kwargs["temperature"] = 0.25

            client = genai.Client(api_key=settings.gemini_api_key.strip())
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
            text = _validate_ai_response(response.text or "", settings.gemini_api_key)
            if text:
                return text, "gemini", model_name

            fallback_text = _answer_locally(question, ctx)
            return (
                fallback_text
                + "\n\n*(Gemini returned an empty response; this answer was generated by SpendWise AI's local analytics engine using your stored data.)*",
                "local",
                "analytics-fallback",
            )
        except Exception as exc:
            # Graceful fallback without leaking API keys or stack traces
            reason = _classify_gemini_error(exc)
            fallback_text = _answer_locally(question, ctx)
            return (
                fallback_text
                + f"\n\n*({reason} This answer was generated directly by SpendWise AI's local analytics engine using your stored data.)*",
                "local",
                "analytics-fallback",
            )

    local_reply = _answer_locally(question, ctx)
    return local_reply, "local", "analytics-engine"
