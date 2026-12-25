# SpendWise AI — Indian Bank CSV Compatibility Report

All formats listed below were tested using **synthetic representative CSV fixtures** in `tests/test_csv_import.py` and `tests/test_indian_banks_csv.py`. No real personal bank statements were used. Real bank export templates can change without notice — users can always adjust column mappings manually during preview.

## Tested Formats Matrix

| Bank / Format | Representative Columns Tested | Preamble / Summary Handling | Date & Amount Features Tested | Test Status |
|---|---|---|---|---|
| **HDFC Bank** | `Date, Narration, Chq./Ref.No., Value Dt, Withdrawal Amt., Deposit Amt., Closing Balance` | Skips metadata lines, `OPENING BALANCE`, and `CLOSING BALANCE` rows even with dates & amounts | `DD/MM/YYYY`, UTF-8 BOM, quoted Indian lakh commas (`"1,10,000.00"`), `₹` symbol | PASS (synthetic) |
| **ICICI Bank** | `S No., Value Date, Transaction Date, Cheque Number, Transaction Remarks, Withdrawal Amount (INR ), Deposit Amount (INR ), Balance (INR )` | Skips account header preamble; normalizes spaces inside `(INR )` | `DD/MM/YYYY`, quoted Indian commas (`"48,760.00"`), debit/credit isolation | PASS (synthetic) |
| **SBI** | `Txn Date, Value Date, Description, Ref No./Cheque No., Debit, Credit, Balance` | Skips `B/F Balance` brought-forward row with date & `Page 1 of 2` footer | `DD Mon YYYY` (`03 Nov 2026`), `BY TRANSFER` / `TO TRANSFER` | PASS (synthetic) |
| **Axis Bank** | `Tran Date, CHQNO, PARTICULARS, DR, CR, BAL, SOL` | Preserves legitimate merchants containing `"page"` (e.g. `BookPage Store`) | `DD-MM-YYYY`, `DR`/`CR` separate columns | PASS (synthetic) |
| **Kotak Mahindra Bank** | `Sl. No., Transaction Date, Value Date, Description, Chq / Ref No, Debit, Credit, Balance, Dr / Cr` | Normalizes spaces around `/` (`Dr / Cr`, `Chq / Ref No`) | `DD-MM-YYYY`, overdraft balance `"500.00 Dr"` parsed as `-500.0` | PASS (synthetic) |
| **Generic Custom CSV** | Arbitrary headers (`Col_D, Col_M, Col_A` or `Date;Description;Amount;Type`) | Manual column remap endpoint (`/imports/{id}/remap`) | ISO dates, signed amounts (`-350.00`), single-letter `D`/`C` type codes, `;` delimiter, Windows-1252/Latin-1 encoding | PASS (synthetic) |

## Safety & Accuracy Checks Verified

- **Never confuses credits with debits** across separate columns, signed values, `(1,200.75)` parentheses, or `Dr`/`Cr`/`D`/`C` indicators.
- **Never imports opening/closing/brought-forward balances** as income or expenses (explicitly logged in row errors).
- **Never silently discards rows**: every row is returned as `valid`, `duplicate`, or `error` with an explicit reason.
- **Duplicate detection**: deterministic SHA-256 fingerprint detects duplicates both inside the same CSV file and against previously imported DB records; whole-file hash warns when re-uploading an identical file.
- **Malicious uploads rejected**: non-CSV/TXT extensions, null-byte binary files (`MZ...` renamed to `.csv`), oversized files (`> MAX_UPLOAD_MB`), and row caps (`> MAX_CSV_ROWS`) are rejected cleanly.

## Known Limitations

- **Unquoted commas inside numeric fields** (malformed CSVs) cannot be auto-repaired.
- **Ambiguous dates** like `03/04/2026` are parsed day-first (`DD/MM/YYYY`), matching standard Indian banking conventions (`03 Apr 2026`), not US `MM/DD/YYYY`.
- **PDF/XLS/XLSX bank statements** are not parsed directly; export as CSV from net banking first.
- **Multi-line wrapped narrations** exported with unescaped newlines in broken CSVs may cause row parse errors (which are surfaced explicitly rather than dropped).
- **Live bank sync (Account Aggregator / OAuth)** is intentionally out of scope — zero bank passwords or OTPs are ever requested.
