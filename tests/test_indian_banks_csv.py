"""Synthetic representative Indian bank CSV compatibility tests (Phase 3).

NOTE: All bank statement fixtures in this file are purely synthetic test data
modeled after common public column structures — NOT real personal bank statements.
"""

from conftest import register_and_get_headers


def test_hdfc_synthetic_statement_skips_opening_closing_balances(client):
    headers, _ = register_and_get_headers(client, "hdfc@example.com", "HdfcPass123")
    csv_data = """HDFC BANK LTD.
Statement of account (SYNTHETIC TEST FIXTURE)

Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance
01/11/2026,OPENING BALANCE,,,0.00,"50,000.00","50,000.00"
02/11/2026,NEFT CR-ACME TECH PVT LTD-SALARY,NEFT99001,02/11/2026,,"1,10,000.00","1,60,000.00"
04/11/2026,UPI/SWIGGY/DINNER/OKICICI,UPI1001,04/11/2026,850.50,,"1,59,149.50"
30/11/2026,CLOSING BALANCE,,,,0.00,"1,59,149.50"
"""
    res = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("synthetic_hdfc.csv", csv_data.encode("utf-8-sig"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["bank_label"] == "HDFC Bank format"
    # Opening/Closing rows MUST be skipped even with dates & deposit amounts!
    assert p["valid_count"] == 2
    assert p["error_count"] == 2
    assert all("summary row skipped" in e["error"].lower() for e in p["errors"])


def test_icici_synthetic_statement_with_inr_paren_whitespace(client):
    headers, _ = register_and_get_headers(client, "icici@example.com", "IciciPass123")
    csv_data = """Detailed Statement (SYNTHETIC)
Account Number,XXXX00001234
S No.,Value Date,Transaction Date,Cheque Number,Transaction Remarks,Withdrawal Amount (INR ),Deposit Amount (INR ),Balance (INR )
1,03/11/2026,03/11/2026,,UPI/ZOMATO/ORDER/OKHDFC,1,240.00,,48,760.00
2,05/11/2026,05/11/2026,,IMPS/FREELANCE PAYOUT/REF12,,25,000.00,73,760.00
"""
    # Properly quote Indian-comma fields as standard CSV exports do
    csv_quoted = """Detailed Statement (SYNTHETIC)
Account Number,XXXX00001234
S No.,Value Date,Transaction Date,Cheque Number,Transaction Remarks,Withdrawal Amount (INR ),Deposit Amount (INR ),Balance (INR )
1,03/11/2026,03/11/2026,,UPI/ZOMATO/ORDER/OKHDFC,"1,240.00",,"48,760.00"
2,05/11/2026,05/11/2026,,IMPS/FREELANCE PAYOUT/REF12,,"25,000.00","73,760.00"
"""
    assert csv_data  # keep unquoted note illustrative only
    res = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("synthetic_icici.csv", csv_quoted.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["bank_label"] == "ICICI Bank format"
    assert p["valid_count"] == 2
    assert p["preview_rows"][0]["txn_type"] == "debit"
    assert p["preview_rows"][0]["amount"] == 1240.0
    assert p["preview_rows"][1]["txn_type"] == "credit"
    assert p["preview_rows"][1]["amount"] == 25000.0


def test_sbi_synthetic_statement_with_brought_forward_and_text_dates(client):
    headers, _ = register_and_get_headers(client, "sbi@example.com", "SbiPass123")
    csv_data = """Account Name,SYNTHETIC USER
Txn Date,Value Date,Description,Ref No./Cheque No.,Debit,Credit,Balance
01 Nov 2026,01 Nov 2026,B/F Balance,,,40000.00,40000.00
03 Nov 2026,03 Nov 2026,BY TRANSFER-NEFT SALARY-CORP,REF901,,75000.00,115000.00
06 Nov 2026,06 Nov 2026,TO TRANSFER-UPI/BESCOM ELECTRICITY,REF902,1850.75,,113149.25
, ,Page 1 of 2,,,,
"""
    res = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("synthetic_sbi.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["bank_label"] == "SBI format"
    assert p["valid_count"] == 2
    assert p["error_count"] == 2  # B/F row + Page 1 of 2 footer


def test_axis_synthetic_statement_preserves_merchant_containing_page(client):
    headers, _ = register_and_get_headers(client, "axis@example.com", "AxisPass123")
    csv_data = """Tran Date,CHQNO,PARTICULARS,DR,CR,BAL,SOL
04-11-2026,,POS/BookPage Store/BOOKS,999.00,,55001.00,001
05-11-2026,,UPI/AIRTEL FIBER/BROADBAND,1179.00,,53822.00,001
07-11-2026,,NEFT/CLIENT DIVIDEND,,4500.00,58322.00,001
"""
    res = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("synthetic_axis.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["bank_label"] == "Axis Bank format"
    assert p["valid_count"] == 3
    assert p["error_count"] == 0
    assert p["preview_rows"][0]["txn_type"] == "debit"
    assert p["preview_rows"][2]["txn_type"] == "credit"


def test_kotak_synthetic_statement_and_overdraft_balance_sign(client):
    headers, _ = register_and_get_headers(client, "kotak@example.com", "KotakPass123")
    csv_data = """Sl. No.,Transaction Date,Value Date,Description,Chq / Ref No,Debit,Credit,Balance,Dr / Cr
1,02-11-2026,02-11-2026,UPI/UBER INDIA/CAB,KOT01,420.00,,"500.00 Dr",DR
2,04-11-2026,04-11-2026,IMPS/REFUND AMAZON,KOT02,,1200.00,"700.00 Cr",CR
"""
    res = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("synthetic_kotak.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["bank_label"] == "Kotak Mahindra format"
    assert p["valid_count"] == 2
    assert p["preview_rows"][0]["txn_type"] == "debit"
    assert p["preview_rows"][0]["balance_after"] == -500.0
    assert p["preview_rows"][1]["txn_type"] == "credit"
    assert p["preview_rows"][1]["balance_after"] == 700.0


def test_generic_csv_latin1_semicolon_single_letter_cd_type(client):
    headers, _ = register_and_get_headers(client, "gen@example.com", "GenPass1234")
    # Windows-1252 / Latin-1 accented café name + semicolon delimiter + single-letter D/C codes
    csv_text = "Date;Description;Amount;Type\n2026-11-08;Café Coffee Day;320.00;D\n2026-11-09;Bonus Credit;10000.00;C\n"
    res = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("custom_eu.csv", csv_text.encode("cp1252"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["valid_count"] == 2
    assert p["preview_rows"][0]["txn_type"] == "debit" and p["preview_rows"][0]["amount"] == 320.0
    assert p["preview_rows"][1]["txn_type"] == "credit" and p["preview_rows"][1]["amount"] == 10000.0


def test_malicious_binary_and_extension_uploads_rejected(client):
    headers, _ = register_and_get_headers(client, "secup@example.com", "SecUpPass123")

    exe_fake_csv = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff"
    r1 = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("evil.csv", exe_fake_csv, "text/csv")},
    )
    assert r1.status_code == 400
    assert "binary" in r1.json()["detail"].lower()

    r2 = client.post(
        "/api/v1/imports/preview",
        headers=headers,
        files={"file": ("script.exe", b"date,desc,amount\n", "application/octet-stream")},
    )
    assert r2.status_code == 400
