"""Tests for bank statement CSV parsing, preamble skipping, Indian formats, mapping, and deduplication."""

from conftest import register_and_get_headers

from app.services.csv_parser import (
    clean_description_and_merchant,
    parse_amount,
    parse_flexible_date,
)


def test_amount_and_date_parsing_edge_cases():
    val, hint = parse_amount("₹1,25,000.50")
    assert float(val) == 125000.50 and hint is None

    val, hint = parse_amount("Rs. 450.00 Dr")
    assert float(val) == 450.0 and hint == "debit"

    val, hint = parse_amount("(1,200.75)")
    assert float(val) == -1200.75 and hint is None

    val, hint = parse_amount("2500 Cr")
    assert float(val) == 2500.0 and hint == "credit"

    assert parse_flexible_date("05/11/2026").isoformat() == "2026-11-05"
    assert parse_flexible_date("05-Nov-2026").isoformat() == "2026-11-05"
    assert parse_flexible_date("2026-11-05").isoformat() == "2026-11-05"

    _clean, merchant = clean_description_and_merchant("UPI/SWIGGY/442198332109/swiggy@okicici/PAYMENT")
    assert "Swiggy" in merchant


def test_hdfc_preamble_csv_preview_confirm_and_duplicate_skip(client):
    headers, _ = register_and_get_headers(client, "csv@example.com", "CsvPass123", "CSV Tester")

    # Simulate HDFC statement with preamble lines, valid rows, invalid row, and intra-file duplicate
    hdfc_csv = """HDFC BANK LIMITED
Account Name,TEST USER
Statement Period,01/11/2026 to 30/11/2026

Date,Narration,Chq./Ref.No.,Withdrawal Amt.,Deposit Amt.,Closing Balance
01/11/2026,NEFT CR-INFOSYS-SALARY,REF1001,,90000.00,150000.00
03/11/2026,UPI/SWIGGY/ORDER/OKICICI,REF1002,"1,250.50",,148749.50
03/11/2026,UPI/SWIGGY/ORDER/OKICICI,REF1002,"1,250.50",,148749.50
bad-date,INVALID ROW,REF1003,100.00,,148649.50
05/11/2026,UPI/NETFLIX.COM/MONTHLY/HDFC,REF1004,₹649.00,,148000.50
"""
    files = {"file": ("hdfc_nov.csv", hdfc_csv.encode("utf-8"), "text/csv")}
    prev = client.post("/api/v1/imports/preview", headers=headers, files=files)
    assert prev.status_code == 200, prev.text
    p = prev.json()
    assert p["valid_count"] == 3
    assert p["duplicate_count"] == 1
    assert p["error_count"] == 1
    assert p["bank_label"] == "HDFC Bank format"

    confirm = client.post(
        f"/api/v1/imports/{p['import_id']}/confirm",
        headers=headers,
        json={"skip_duplicates": True},
    )
    assert confirm.status_code == 200, confirm.text
    c = confirm.json()
    assert c["imported_count"] == 3
    assert c["duplicate_count"] == 1
    assert c["error_count"] == 1

    # Re-uploading exact same CSV detects file hash & flags all 3 previously imported rows as duplicates
    prev2 = client.post("/api/v1/imports/preview", headers=headers, files=files)
    assert prev2.status_code == 200
    assert prev2.json()["file_already_imported"] is True
    assert prev2.json()["valid_count"] == 0
    assert prev2.json()["duplicate_count"] == 4

    # Cancel second import cleanly
    cancel = client.post(f"/api/v1/imports/{prev2.json()['import_id']}/cancel", headers=headers)
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"

    # Dashboard numbers match exact imported values
    dash = client.get("/api/v1/analytics/dashboard?month=2026-11", headers=headers).json()
    assert dash["summary"]["monthly_income"] == 90000.0
    assert dash["summary"]["monthly_expenses"] == 1899.5
    assert dash["summary"]["monthly_savings"] == 88100.5


def test_manual_column_remap_single_signed_amount(client):
    headers, _ = register_and_get_headers(client, "remap@example.com", "RemapPass1")

    custom_csv = """Col_D,Col_M,Col_A
2026-11-12,UBER TRIP,-350.00
2026-11-13,FREELANCE PAYOUT,15000.00
"""
    files = {"file": ("custom.csv", custom_csv.encode("utf-8"), "text/csv")}
    prev = client.post("/api/v1/imports/preview", headers=headers, files=files)
    assert prev.status_code == 200
    imp_id = prev.json()["import_id"]

    remap = client.post(
        f"/api/v1/imports/{imp_id}/remap",
        headers=headers,
        json={"mapping": {"date": "Col_D", "description": "Col_M", "amount": "Col_A"}},
    )
    assert remap.status_code == 200, remap.text
    assert remap.json()["valid_count"] == 2
    rows = remap.json()["preview_rows"]
    assert rows[0]["txn_type"] == "debit" and rows[0]["amount"] == 350.0
    assert rows[1]["txn_type"] == "credit" and rows[1]["amount"] == 15000.0
