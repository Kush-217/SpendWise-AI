"""Downloadable financial reports endpoints (JSON preview, CSV export, PDF export)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import get_current_user
from app.services.report_service import export_report_csv, export_report_pdf, generate_report_data

router = APIRouter(prefix="/reports", tags=["Financial Reports"])


@router.get("/preview")
def preview_report(
    report_type: str = Query(default="monthly", pattern="^(monthly|annual|category|subscriptions|income_vs_expense)$"),
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return generate_report_data(db, current_user.id, report_type=report_type, month=month, year=year)


@router.get("/export/csv")
def download_report_csv(
    report_type: str = Query(default="monthly", pattern="^(monthly|annual|category|subscriptions|income_vs_expense)$"),
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = generate_report_data(db, current_user.id, report_type=report_type, month=month, year=year)
    csv_text = export_report_csv(report)
    suffix = month or (str(year) if year else "summary")
    filename = f"spendwise-{report_type}-{suffix}.csv"
    return Response(
        content=csv_text.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/export/pdf")
def download_report_pdf(
    report_type: str = Query(default="monthly", pattern="^(monthly|annual|category|subscriptions|income_vs_expense)$"),
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = generate_report_data(db, current_user.id, report_type=report_type, month=month, year=year)
    pdf_bytes = export_report_pdf(report, currency=current_user.currency, user_name=current_user.full_name)
    suffix = month or (str(year) if year else "summary")
    filename = f"spendwise-{report_type}-{suffix}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
