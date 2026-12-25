"""Financial report generation service (JSON, safe CSV, and branded PDF)."""

from __future__ import annotations

import calendar
import csv
import io
from datetime import date
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

from sqlalchemy.orm import Session

from app.constants import SUPPORTED_CURRENCIES
from app.models import Subscription, Transaction
from app.services.analytics_engine import build_dashboard_summary, month_bounds


def _csv_safe(value: Any) -> str:
    """Prevent CSV formula injection in spreadsheet tools (including leading whitespace)."""
    text = "" if value is None else str(value)
    stripped = text.lstrip(" \t\r\n")
    if text and (text[0] in ("=", "+", "-", "@", "\t", "\r") or (stripped and stripped[0] in ("=", "+", "-", "@"))):
        return "'" + text
    return text


def _pdf_currency(amount: float, currency: str) -> str:
    # Standard Helvetica PDF fonts handle ASCII codes reliably; use INR/Rs. fallback for ₹ glyph
    code_prefix = {"INR": "INR ", "USD": "$", "EUR": "EUR ", "GBP": "GBP "}.get(currency, f"{currency} ")
    return f"{code_prefix}{amount:,.2f}"


def generate_report_data(
    db: Session,
    user_id: str,
    report_type: str,
    month: Optional[str] = None,
    year: Optional[int] = None,
) -> Dict[str, Any]:
    """Generate structured report payload from real DB transactions."""
    today = date.today()
    if report_type == "monthly":
        active_month = month or today.strftime("%Y-%m")
        start, end = month_bounds(active_month)
        dash = build_dashboard_summary(db, user_id, start_date=start, end_date=end, month=active_month)
        txns = (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id, Transaction.txn_date >= start, Transaction.txn_date <= end)
            .order_by(Transaction.txn_date.desc())
            .all()
        )
        return {
            "report_type": "monthly",
            "title": f"Monthly Financial Report — {active_month}",
            "period_label": f"{start.isoformat()} to {end.isoformat()}",
            "summary": dash["summary"],
            "comparison": dash["comparison"],
            "categories": dash["expense_breakdown"],
            "transactions": [
                {
                    "date": t.txn_date.isoformat(),
                    "merchant": t.merchant,
                    "description": t.clean_description,
                    "category": t.category,
                    "type": t.txn_type,
                    "amount": float(t.amount),
                    "reference": t.reference_no or "",
                }
                for t in txns
            ],
        }

    if report_type == "annual":
        target_year = year or today.year
        start = date(target_year, 1, 1)
        end = date(target_year, 12, 31)
        txns = (
            db.query(Transaction)
            .filter(Transaction.user_id == user_id, Transaction.txn_date >= start, Transaction.txn_date <= end)
            .order_by(Transaction.txn_date.asc())
            .all()
        )
        monthly_map: Dict[str, Dict[str, float]] = {
            f"{target_year}-{m:02d}": {"income": 0.0, "expenses": 0.0}
            for m in range(1, 13)
        }
        cat_map: Dict[str, float] = {}
        total_inc = 0.0
        total_exp = 0.0
        for t in txns:
            mk = t.txn_date.strftime("%Y-%m")
            amt = float(t.amount)
            if t.txn_type == "credit":
                monthly_map[mk]["income"] += amt
                total_inc += amt
            else:
                monthly_map[mk]["expenses"] += amt
                total_exp += amt
                cat_map[t.category] = cat_map.get(t.category, 0.0) + amt

        monthly_rows = [
            {
                "month": mk,
                "label": f"{calendar.month_abbr[int(mk[5:7])]} {target_year}",
                "income": round(vals["income"], 2),
                "expenses": round(vals["expenses"], 2),
                "savings": round(vals["income"] - vals["expenses"], 2),
            }
            for mk, vals in sorted(monthly_map.items())
        ]
        categories = [
            {
                "category": cat,
                "amount": round(amt, 2),
                "percentage": round((amt / total_exp) * 100, 1) if total_exp > 0 else 0.0,
            }
            for cat, amt in sorted(cat_map.items(), key=lambda kv: -kv[1])
        ]
        return {
            "report_type": "annual",
            "title": f"Annual Financial Report — {target_year}",
            "period_label": f"{start.isoformat()} to {end.isoformat()}",
            "summary": {
                "income": round(total_inc, 2),
                "expenses": round(total_exp, 2),
                "savings": round(total_inc - total_exp, 2),
                "savings_percentage": round(((total_inc - total_exp) / total_inc) * 100, 1) if total_inc > 0 else 0.0,
                "transaction_count": len(txns),
            },
            "monthly_breakdown": monthly_rows,
            "categories": categories,
        }

    if report_type == "category":
        active_month = month or today.strftime("%Y-%m")
        start, end = month_bounds(active_month)
        dash = build_dashboard_summary(db, user_id, start_date=start, end_date=end, month=active_month)
        return {
            "report_type": "category",
            "title": f"Category-Wise Expense Report — {active_month}",
            "period_label": f"{start.isoformat()} to {end.isoformat()}",
            "summary": {
                "total_expenses": dash["summary"]["monthly_expenses"],
                "transaction_count": dash["summary"]["transaction_count"],
            },
            "categories": dash["expense_breakdown"],
        }

    if report_type == "subscriptions":
        subs = (
            db.query(Subscription)
            .filter(Subscription.user_id == user_id)
            .order_by(Subscription.status.asc(), Subscription.annual_cost.desc())
            .all()
        )
        active_annual = sum(float(s.annual_cost) for s in subs if s.status == "active")
        return {
            "report_type": "subscriptions",
            "title": "Recurring Subscriptions Report",
            "period_label": f"As of {today.isoformat()}",
            "summary": {
                "total_count": len(subs),
                "active_count": sum(1 for s in subs if s.status == "active"),
                "active_monthly_cost": round(active_annual / 12.0, 2),
                "active_annual_cost": round(active_annual, 2),
            },
            "subscriptions": [
                {
                    "name": s.name,
                    "merchant": s.merchant,
                    "amount": float(s.amount),
                    "frequency": s.frequency,
                    "annual_cost": float(s.annual_cost),
                    "status": s.status,
                    "origin": s.origin,
                    "is_confirmed": s.is_confirmed,
                    "next_payment_date": s.next_payment_date.isoformat() if s.next_payment_date else "",
                }
                for s in subs
            ],
        }

    # income_vs_expense (last 12 months)
    txns = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.txn_date.asc())
        .all()
    )
    monthly_map = {}
    for t in txns:
        mk = t.txn_date.strftime("%Y-%m")
        monthly_map.setdefault(mk, {"income": 0.0, "expenses": 0.0})
        if t.txn_type == "credit":
            monthly_map[mk]["income"] += float(t.amount)
        else:
            monthly_map[mk]["expenses"] += float(t.amount)

    series = [
        {
            "month": mk,
            "income": round(v["income"], 2),
            "expenses": round(v["expenses"], 2),
            "savings": round(v["income"] - v["expenses"], 2),
            "savings_rate": round(((v["income"] - v["expenses"]) / v["income"]) * 100, 1) if v["income"] > 0 else 0.0,
        }
        for mk, v in sorted(monthly_map.items())[-12:]
    ]
    tot_inc = sum(r["income"] for r in series)
    tot_exp = sum(r["expenses"] for r in series)
    return {
        "report_type": "income_vs_expense",
        "title": "Income vs Expenses Report (Up to 12 Months)",
        "period_label": f"{series[0]['month']} to {series[-1]['month']}" if series else "No data",
        "summary": {
            "total_income": round(tot_inc, 2),
            "total_expenses": round(tot_exp, 2),
            "net_savings": round(tot_inc - tot_exp, 2),
            "months": len(series),
        },
        "series": series,
    }


def export_report_csv(report: Dict[str, Any]) -> str:
    """Serialize any report payload into formula-safe CSV text."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    rtype = report["report_type"]
    writer.writerow([_csv_safe(report["title"])])
    writer.writerow(["Period", _csv_safe(report["period_label"])])
    writer.writerow([])

    if rtype == "monthly":
        writer.writerow(["Date", "Merchant", "Description", "Category", "Type", "Amount", "Reference"])
        for row in report.get("transactions", []):
            writer.writerow([
                _csv_safe(row["date"]),
                _csv_safe(row["merchant"]),
                _csv_safe(row["description"]),
                _csv_safe(row["category"]),
                _csv_safe(row["type"]),
                f"{row['amount']:.2f}",
                _csv_safe(row["reference"]),
            ])
    elif rtype == "annual":
        writer.writerow(["Month", "Income", "Expenses", "Savings"])
        for row in report.get("monthly_breakdown", []):
            writer.writerow([row["month"], f"{row['income']:.2f}", f"{row['expenses']:.2f}", f"{row['savings']:.2f}"])
        writer.writerow([])
        writer.writerow(["Category", "Amount", "Share (%)"])
        for row in report.get("categories", []):
            writer.writerow([_csv_safe(row["category"]), f"{row['amount']:.2f}", f"{row['percentage']:.1f}"])
    elif rtype == "category":
        writer.writerow(["Category", "Amount", "Transactions", "Share (%)"])
        for row in report.get("categories", []):
            writer.writerow([
                _csv_safe(row["category"]),
                f"{row['amount']:.2f}",
                row.get("count", 0),
                f"{row['percentage']:.1f}",
            ])
    elif rtype == "subscriptions":
        writer.writerow(["Name", "Merchant", "Amount", "Frequency", "Annual Cost", "Status", "Origin", "Confirmed", "Next Payment"])
        for row in report.get("subscriptions", []):
            writer.writerow([
                _csv_safe(row["name"]),
                _csv_safe(row["merchant"]),
                f"{row['amount']:.2f}",
                row["frequency"],
                f"{row['annual_cost']:.2f}",
                row["status"],
                row["origin"],
                "Yes" if row["is_confirmed"] else "No",
                _csv_safe(row["next_payment_date"]),
            ])
    else:
        writer.writerow(["Month", "Income", "Expenses", "Savings", "Savings Rate (%)"])
        for row in report.get("series", []):
            writer.writerow([
                row["month"],
                f"{row['income']:.2f}",
                f"{row['expenses']:.2f}",
                f"{row['savings']:.2f}",
                f"{row['savings_rate']:.1f}",
            ])

    return buf.getvalue()


def export_report_pdf(report: Dict[str, Any], currency: str = "INR", user_name: str = "") -> bytes:
    """Render a branded deep-forest-green PDF report using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    forest = colors.HexColor("#143d2b")
    sage = colors.HexColor("#ecfdf5")
    border_grey = colors.HexColor("#d1d5db")
    text_muted = colors.HexColor("#4b5563")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=report["title"],
        author="SpendWise AI",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("SWTitle", parent=styles["Heading1"], textColor=colors.white, fontSize=18, leading=22)
    sub_style = ParagraphStyle("SWSub", parent=styles["Normal"], textColor=colors.HexColor("#d1fae5"), fontSize=9.5, leading=13)
    h2_style = ParagraphStyle("SWH2", parent=styles["Heading2"], textColor=forest, fontSize=12.5, spaceBefore=12, spaceAfter=6)
    note_style = ParagraphStyle("SWNote", parent=styles["Normal"], textColor=text_muted, fontSize=8.5, leading=12)

    elements: List[Any] = []

    banner = Table(
        [
            [Paragraph("SpendWise AI", sub_style)],
            [Paragraph(xml_escape(str(report["title"])), title_style)],
            [Paragraph(xml_escape(f"Period: {report['period_label']}" + (f"  |  Prepared for: {user_name}" if user_name else "")), sub_style)],
        ],
        colWidths=[doc.width],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), forest),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
            ]
        )
    )
    elements.append(banner)
    elements.append(Spacer(1, 10))

    # Summary KPI row
    summary = report.get("summary", {})
    kpi_items = []
    for k, v in list(summary.items())[:4]:
        if isinstance(v, (int, float)) and not k.endswith("_count") and not k.endswith("months") and "percentage" not in k and "rate" not in k:
            display = _pdf_currency(float(v), currency)
        elif "percentage" in k or "rate" in k:
            display = f"{float(v):.1f}%"
        elif isinstance(v, bool):
            display = "Yes" if v else "No"
        elif v is None:
            display = "-"
        else:
            display = str(v)
        label = k.replace("_", " ").title()
        kpi_items.append((label, display))

    if kpi_items:
        kpi_table = Table(
            [[label for label, _ in kpi_items], [val for _, val in kpi_items]],
            colWidths=[doc.width / len(kpi_items)] * len(kpi_items),
        )
        kpi_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), sage),
                    ("BOX", (0, 0), (-1, -1), 0.75, border_grey),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, border_grey),
                    ("TEXTCOLOR", (0, 0), (-1, 0), text_muted),
                    ("FONTSIZE", (0, 0), (-1, 0), 8),
                    ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 1), (-1, 1), forest),
                    ("FONTSIZE", (0, 1), (-1, 1), 11),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        elements.append(kpi_table)
        elements.append(Spacer(1, 8))

    def _styled_table(headers: List[str], rows: List[List[str]], col_widths=None):
        data = [headers] + rows
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), forest),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                    ("FONTSIZE", (0, 1), (-1, -1), 8),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, border_grey),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return t

    rtype = report["report_type"]
    if rtype in ("monthly", "annual", "category") and report.get("categories"):
        elements.append(Paragraph("Category Breakdown", h2_style))
        rows = [
            [
                str(c["category"]),
                _pdf_currency(float(c["amount"]), currency),
                str(c.get("count", "-")),
                f"{float(c['percentage']):.1f}%",
            ]
            for c in report["categories"]
        ]
        elements.append(_styled_table(["Category", "Amount", "Count", "Share"], rows))

    if rtype == "monthly" and report.get("transactions"):
        elements.append(Paragraph(f"Transactions (showing up to 60 of {len(report['transactions'])})", h2_style))
        rows = [
            [
                t["date"],
                t["merchant"][:28],
                t["category"],
                t["type"].title(),
                _pdf_currency(float(t["amount"]), currency),
            ]
            for t in report["transactions"][:60]
        ]
        elements.append(_styled_table(["Date", "Merchant", "Category", "Type", "Amount"], rows))

    if rtype == "annual" and report.get("monthly_breakdown"):
        elements.append(Paragraph("Monthly Income vs Expenses", h2_style))
        rows = [
            [
                r["label"],
                _pdf_currency(float(r["income"]), currency),
                _pdf_currency(float(r["expenses"]), currency),
                _pdf_currency(float(r["savings"]), currency),
            ]
            for r in report["monthly_breakdown"]
        ]
        elements.append(_styled_table(["Month", "Income", "Expenses", "Savings"], rows))

    if rtype == "subscriptions" and report.get("subscriptions"):
        elements.append(Paragraph("Subscriptions Inventory", h2_style))
        rows = [
            [
                s["name"][:26],
                _pdf_currency(float(s["amount"]), currency),
                s["frequency"].title(),
                _pdf_currency(float(s["annual_cost"]), currency),
                s["status"].title(),
                "Confirmed" if s["is_confirmed"] else "Detected",
            ]
            for s in report["subscriptions"]
        ]
        elements.append(_styled_table(["Name", "Amount", "Freq.", "Annual Est.", "Status", "Verification"], rows))

    if rtype == "income_vs_expense" and report.get("series"):
        elements.append(Paragraph("Income vs Expenses Series", h2_style))
        rows = [
            [
                r["month"],
                _pdf_currency(float(r["income"]), currency),
                _pdf_currency(float(r["expenses"]), currency),
                _pdf_currency(float(r["savings"]), currency),
                f"{float(r['savings_rate']):.1f}%",
            ]
            for r in report["series"]
        ]
        elements.append(_styled_table(["Month", "Income", "Expenses", "Savings", "Savings Rate"], rows))

    elements.append(Spacer(1, 14))
    elements.append(
        Paragraph(
            f"Generated by SpendWise AI on {date.today().isoformat()}. "
            "All figures reflect stored user transactions. Projections and insights are informational only, not financial advice.",
            note_style,
        )
    )
    doc.build(elements)
    return buf.getvalue()
