"""Robust bank statement CSV parser tailored for Indian and global banks.

Supports HDFC, ICICI, SBI, Axis, Kotak, Yes Bank, and generic CSV layouts:
- Encoding detection (UTF-8, UTF-8-SIG, Windows-1252, Latin-1)
- Preamble metadata row skipping (auto-detects the actual table header row)
- Automatic column detection + manual column mapping override
- Separate Debit/Credit columns OR single signed/typed Amount column
- Flexible date formats (DD/MM/YYYY, DD-MM-YY, DD Mon YYYY, YYYY-MM-DD, etc.)
- Currency symbols (₹, Rs., INR, $, €, £), Indian lakh commas, Cr/Dr suffixes
- Merchant name extraction & narration cleaning
- Deterministic SHA-256 duplicate fingerprinting (DB + intra-file)
- Explicit error reporting — never silently discards rows
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Set, Tuple

from charset_normalizer import from_bytes

from app.constants import CSV_COLUMN_ALIASES
from app.schemas import ColumnMapping, ImportPreviewRow
from app.services.categorizer import CategorizationEngine

SUPPORTED_DATE_FORMATS = (
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d.%m.%Y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%d %B %Y",
    "%d-%b-%y",
    "%d/%b/%Y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%m-%d-%Y",
    "%Y-%m-%d %H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M:%S",
)

FOOTER_MARKERS = (
    "opening balance",
    "closing balance",
    "statement summary",
    "generated on",
    "total withdrawal",
    "total deposit",
    "grand total",
    "end of statement",
    "***",
)

# Summary/balance descriptions that must never be imported even when a date is present
NON_TRANSACTION_BALANCE_RE = re.compile(
    r"^\s*(?:opening\s+balance|closing\s+balance|balance\s+(?:b/f|c/f|brought\s+forward|carried\s+forward)"
    r"|b/f(?:\s+balance)?|c/f(?:\s+balance)?|brought\s+forward|carried\s+forward"
    r"|total\s+debits?|total\s+credits?|total\s+withdrawals?|total\s+deposits?"
    r"|grand\s+total|statement\s+summary|end\s+of\s+statement)\b",
    flags=re.IGNORECASE,
)


def decode_csv_bytes(content: bytes) -> str:
    """Safely decode CSV bytes across UTF-8 BOM, UTF-8, Windows-1252, and Latin-1.

    Rejects binary payloads (null bytes or excessive control characters).
    """
    if not content:
        raise ValueError("Uploaded file is empty.")
    if b"\x00" in content[:8192]:
        raise ValueError("Uploaded file appears to be binary rather than a text CSV statement.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        detected = from_bytes(content).best()
        if detected is not None:
            text = str(detected)
        else:
            text = content.decode("latin-1", errors="replace")

    sample = text[:4096]
    if sample:
        ctrl_count = sum(1 for ch in sample if ord(ch) < 32 and ch not in ("\t", "\r", "\n"))
        if ctrl_count / len(sample) > 0.05:
            raise ValueError("Uploaded file contains unexpected binary control characters.")
    return text


def _normalize_header(header: str) -> str:
    cleaned = (header or "").replace("\ufeff", "").strip().lower()
    cleaned = re.sub(r"\s*/\s*", "/", cleaned)
    cleaned = re.sub(r"\(\s+", "(", cleaned)
    cleaned = re.sub(r"\s+\)", ")", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _detect_delimiter(sample: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        counts = {",": sample.count(","), ";": sample.count(";"), "\t": sample.count("\t"), "|": sample.count("|")}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def _header_alias_score(row: List[str]) -> int:
    normalized = [_normalize_header(c) for c in row if c and c.strip()]
    if len(normalized) < 2:
        return 0
    score = 0
    all_aliases = {alias for aliases in CSV_COLUMN_ALIASES.values() for alias in aliases}
    for cell in normalized:
        if cell in all_aliases:
            score += 3
        elif any(alias in cell for alias in ("date", "narration", "description", "particular", "withdrawal", "deposit", "debit", "credit", "amount", "balance", "ref")):
            score += 1
    return score


def parse_csv_table(content: bytes, max_rows: int = 25000) -> Tuple[List[str], List[Tuple[int, List[str]]]]:
    """Decode CSV, skip bank metadata preambles, and return (headers, numbered_rows)."""
    text = decode_csv_bytes(content)
    lines = text.splitlines()
    non_empty_sample = "\n".join(lines[:40])
    delimiter = _detect_delimiter(non_empty_sample)

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    all_rows: List[Tuple[int, List[str]]] = []
    for idx, row in enumerate(reader, start=1):
        if len(all_rows) >= max_rows + 50:
            raise ValueError(f"CSV exceeds the maximum supported limit of {max_rows} rows.")
        if any(cell.strip() for cell in row):
            all_rows.append((idx, [cell.strip() for cell in row]))

    if not all_rows:
        raise ValueError("No readable rows found in the CSV file.")

    # Auto-detect real header row among the first 30 non-empty rows (handles bank preambles)
    best_pos = 0
    best_score = -1
    for pos in range(min(len(all_rows), 30)):
        score = _header_alias_score(all_rows[pos][1])
        if score > best_score:
            best_score = score
            best_pos = pos

    raw_headers = all_rows[best_pos][1]
    headers: List[str] = []
    seen: Dict[str, int] = {}
    for col_idx, h in enumerate(raw_headers, start=1):
        base = h.replace("\ufeff", "").strip() or f"Column_{col_idx}"
        if base in seen:
            seen[base] += 1
            headers.append(f"{base}_{seen[base]}")
        else:
            seen[base] = 1
            headers.append(base)

    data_rows = all_rows[best_pos + 1 :]
    if len(data_rows) > max_rows:
        raise ValueError(f"CSV contains {len(data_rows)} data rows, exceeding limit of {max_rows}.")
    return headers, data_rows


def detect_column_mapping(headers: List[str]) -> ColumnMapping:
    """Automatically map CSV headers to canonical SpendWise fields."""
    mapping: Dict[str, Optional[str]] = {field: None for field in CSV_COLUMN_ALIASES}
    used_headers: Set[str] = set()
    norm_headers = [(h, _normalize_header(h)) for h in headers]

    # Pass 1: exact alias matches
    for field, aliases in CSV_COLUMN_ALIASES.items():
        for h, nh in norm_headers:
            if h in used_headers:
                continue
            if nh in aliases:
                mapping[field] = h
                used_headers.add(h)
                break

    # Pass 2: substring matches for still-unmapped fields
    for field, aliases in CSV_COLUMN_ALIASES.items():
        if mapping[field] is not None:
            continue
        for h, nh in norm_headers:
            if h in used_headers:
                continue
            if any(len(alias) >= 3 and alias in nh for alias in aliases):
                mapping[field] = h
                used_headers.add(h)
                break

    # Prefer separate debit/credit over generic amount if both detected nicely
    return ColumnMapping(**mapping)


def detect_bank_label(headers: List[str], filename: str = "") -> Optional[str]:
    """Best-effort bank format label for UX display."""
    joined = " ".join(_normalize_header(h) for h in headers)
    fname = (filename or "").lower()
    if "hdfc" in fname or ("narration" in joined and "withdrawal amt." in joined and "chq./ref.no." in joined):
        return "HDFC Bank format"
    if "icici" in fname or ("transaction remarks" in joined and "withdrawal amount" in joined):
        return "ICICI Bank format"
    if "sbi" in fname or ("txn date" in joined and "debit" in joined and "credit" in joined):
        return "SBI format"
    if "axis" in fname or ("tran date" in joined and "particulars" in joined and "dr" in joined):
        return "Axis Bank format"
    if "kotak" in fname or ("chq/ref number" in joined):
        return "Kotak Mahindra format"
    return "Generic bank CSV"


def parse_flexible_date(raw: str) -> date:
    """Parse common Indian and international date strings into a date object."""
    text = re.sub(r"\s+", " ", (raw or "").strip())
    if not text:
        raise ValueError("Missing transaction date.")
    # Strip ordinal suffixes like 1st, 2nd, 3rd, 4th
    text = re.sub(r"\b(\d{1,2})(st|nd|rd|th)\b", r"\1", text, flags=re.IGNORECASE)
    for fmt in SUPPORTED_DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # ISO prefix fallback (e.g. 2026-03-14T10:22:00Z)
    iso_match = re.match(r"^(\d{4}-\d{2}-\d{2})", text)
    if iso_match:
        return datetime.strptime(iso_match.group(1), "%Y-%m-%d").date()
    raise ValueError(f"Unrecognized date format: '{raw}'.")


def parse_amount(raw: Optional[str]) -> Tuple[Optional[Decimal], Optional[str]]:
    """Parse monetary values supporting currency symbols, commas, parentheses, Cr/Dr.

    Returns (signed_decimal_or_none, explicit_direction_hint 'debit'|'credit'|None).
    """
    if raw is None:
        return None, None
    text = str(raw).strip()
    if not text or text in ("-", "--", "N/A", "NA", "null", "None", "."):
        return None, None

    direction_hint: Optional[str] = None
    upper = text.upper()
    if re.search(r"\b(CR|CREDIT)\b\.?$", upper):
        direction_hint = "credit"
        text = re.sub(r"\b(CR|CREDIT)\b\.?$", "", text, flags=re.IGNORECASE).strip()
    elif re.search(r"\b(DR|DEBIT)\b\.?$", upper):
        direction_hint = "debit"
        text = re.sub(r"\b(DR|DEBIT)\b\.?$", "", text, flags=re.IGNORECASE).strip()

    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()

    # Remove currency symbols and words (handle trailing dot on "Rs." / "INR." cleanly)
    text = re.sub(r"(?i)\b(?:INR|USD|EUR|GBP)\b\.?|\bRS\.?(?=\s|\d|$)", "", text)
    text = text.replace("₹", "").replace("$", "").replace("€", "").replace("£", "").replace(" ", "")
    text = text.replace(",", "")

    if text.startswith("+"):
        text = text[1:]
    elif text.startswith("-"):
        negative = True
        text = text[1:]

    if not text:
        return None, direction_hint

    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"Invalid amount value: '{raw}'.")

    if negative:
        value = -value
    return value, direction_hint


def clean_description_and_merchant(raw_description: str) -> Tuple[str, str]:
    """Normalize bank narration and extract a readable merchant name."""
    raw = re.sub(r"\s+", " ", (raw_description or "").strip())
    if not raw:
        return "Untitled transaction", "Unknown Merchant"

    cleaned = raw
    # Common Indian banking prefixes (UPI, NEFT, IMPS, RTGS, POS, ATM, ACH)
    upi_match = re.match(
        r"^(?:UPI|IMPS|NEFT|RTGS|ACH|MMT|POS|ECS|NACH|ATM)[\s/\-:]+(.*)$",
        raw,
        flags=re.IGNORECASE,
    )
    if upi_match:
        body = upi_match.group(1)
        # Split UPI slash/hyphen delimited tokens
        parts = [p.strip() for p in re.split(r"[/|]+", body) if p.strip()]
        meaningful: List[str] = []
        for p in parts:
            # Skip purely numeric reference numbers or short banking codes
            if re.fullmatch(r"\d{6,}", p):
                continue
            if re.fullmatch(r"(CR|DR|UPI|PAY|REF|NA|IN|INB|MOB)", p, flags=re.IGNORECASE):
                continue
            if re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", p, flags=re.IGNORECASE):  # IFSC code
                continue
            # Strip VPA domain suffix (merchant@okicici -> merchant)
            p = re.sub(r"@[a-zA-Z0-9.\-_]+$", "", p)
            p = re.sub(r"^(?:T|TXN|UTR|REF|ORD)[\-_:]?\d+$", "", p, flags=re.IGNORECASE).strip()
            p = re.sub(r"\b(?:XX|XXXX|\*{2,})\d{2,4}\b", "", p).strip()
            if p and not re.fullmatch(r"[\d.\-_]+", p):
                meaningful.append(p)
        candidate = meaningful[0] if meaningful else body
    else:
        candidate = raw

    # Remove trailing location/reference noise
    candidate = re.sub(r"\b(?:REF|UTR|TXN|NO|ID)[:#\s]*[A-Z0-9]{5,}\b", "", candidate, flags=re.IGNORECASE)
    candidate = re.sub(r"\b\d{8,}\b", "", candidate)
    candidate = re.sub(r"[_*]+", " ", candidate)
    candidate = re.sub(r"\s+", " ", candidate).strip(" -/.,;:")

    # Strip known bank/gateway prefixes inside merchant name
    candidate = re.sub(r"^(?:PAYTM[\s\-]|RAZORPAY[\s\-]|RZP[\s\*]|PAYU[\s\-]|BILLDESK[\s\-]|AMZN\s+MKTP\s*)", "", candidate, flags=re.IGNORECASE).strip()
    if not candidate:
        candidate = raw[:40]

    # Friendly casing (preserve short uppercase acronyms like KFC, PVR, LIC)
    words = []
    for w in candidate.split()[:5]:
        if w.isupper() and len(w) <= 3:
            words.append(w)
        else:
            words.append(w.capitalize())
    merchant = " ".join(words)[:120].strip() or "Unknown Merchant"

    cleaned_desc = re.sub(r"\s+", " ", cleaned)[:280]
    return cleaned_desc, merchant


def compute_fingerprint(
    txn_date: date,
    amount: float,
    txn_type: str,
    merchant: str,
    reference_no: Optional[str] = None,
    raw_description: str = "",
) -> str:
    """Create a deterministic SHA-256 hash to prevent duplicate imports."""
    norm_merchant = re.sub(r"[^a-z0-9]", "", merchant.lower())[:40]
    norm_ref = re.sub(r"[^a-z0-9]", "", (reference_no or "").lower())
    norm_desc = re.sub(r"[^a-z0-9]", "", raw_description.lower())[:60]
    payload = f"{txn_date.isoformat()}|{amount:.2f}|{txn_type}|{norm_merchant}|{norm_ref or norm_desc}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_file_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _get_cell(row_dict: Dict[str, str], col_name: Optional[str]) -> str:
    if not col_name:
        return ""
    return (row_dict.get(col_name) or "").strip()


def process_csv_rows(
    headers: List[str],
    data_rows: List[Tuple[int, List[str]]],
    mapping: ColumnMapping,
    existing_fingerprints: Set[str],
    categorizer: CategorizationEngine,
) -> Tuple[List[ImportPreviewRow], List[Dict[str, Any]], int, int, int]:
    """Validate, clean, categorize, and deduplicate every CSV row.

    Returns (preview_rows, errors, valid_count, duplicate_count, error_count).
    """
    if not mapping.date:
        raise ValueError("Please map a Date column before importing.")
    if not mapping.description:
        raise ValueError("Please map a Description / Narration column before importing.")
    if not (mapping.debit or mapping.credit or mapping.amount):
        raise ValueError("Please map either Debit/Credit columns or an Amount column.")

    preview_rows: List[ImportPreviewRow] = []
    errors: List[Dict[str, Any]] = []
    seen_in_file: Set[str] = set()
    valid_count = 0
    duplicate_count = 0
    error_count = 0

    for row_number, cells in data_rows:
        # Pad short rows safely
        padded = cells + [""] * max(0, len(headers) - len(cells))
        row_dict = {headers[i]: padded[i] for i in range(len(headers))}

        raw_date = _get_cell(row_dict, mapping.date)
        raw_desc = _get_cell(row_dict, mapping.description)
        raw_ref = _get_cell(row_dict, mapping.reference) or None
        raw_bal = _get_cell(row_dict, mapping.balance)
        raw_type = _get_cell(row_dict, mapping.type).lower()

        # Skip obvious footer/summary/opening/closing balance lines explicitly
        joined_low = " ".join(cells).lower()
        is_footer_row = (
            (any(marker in joined_low for marker in FOOTER_MARKERS) or bool(re.search(r"\bpage\s+\d+\b", joined_low)))
            and not raw_date
        )
        is_balance_summary = bool(raw_desc and NON_TRANSACTION_BALANCE_RE.search(raw_desc))
        if is_footer_row or is_balance_summary:
            error_count += 1
            msg = (
                "Opening/closing balance summary row skipped (not imported as a transaction)."
                if is_balance_summary
                else "Summary/footer row skipped."
            )
            errors.append({"row_number": row_number, "error": msg, "raw": raw_desc[:120] or joined_low[:120]})
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_number,
                    txn_date=raw_date or None,
                    raw_description=raw_desc or joined_low[:120],
                    clean_description="",
                    merchant="",
                    status="error",
                    error=msg,
                )
            )
            continue

        try:
            txn_date = parse_flexible_date(raw_date)
            if not raw_desc:
                raise ValueError("Missing transaction description.")

            amount_dec: Optional[Decimal] = None
            txn_type: Optional[str] = None

            if mapping.debit or mapping.credit:
                debit_val, _ = parse_amount(_get_cell(row_dict, mapping.debit)) if mapping.debit else (None, None)
                credit_val, _ = parse_amount(_get_cell(row_dict, mapping.credit)) if mapping.credit else (None, None)

                debit_pos = abs(debit_val) if debit_val is not None and debit_val != 0 else None
                credit_pos = abs(credit_val) if credit_val is not None and credit_val != 0 else None

                if debit_pos and not credit_pos:
                    amount_dec = debit_pos
                    txn_type = "debit"
                elif credit_pos and not debit_pos:
                    amount_dec = credit_pos
                    txn_type = "credit"
                elif debit_pos and credit_pos:
                    raise ValueError("Both debit and credit contain non-zero values on the same row.")

            if amount_dec is None and mapping.amount:
                amt_val, dir_hint = parse_amount(_get_cell(row_dict, mapping.amount))
                if amt_val is None or amt_val == 0:
                    raise ValueError("Missing or zero transaction amount.")
                if dir_hint:
                    txn_type = dir_hint
                elif raw_type:
                    rt = raw_type.strip().rstrip(".")
                    if rt in ("c", "cr", "credit", "dep", "deposit", "in") or rt.startswith(("credit", "deposit")):
                        txn_type = "credit"
                    elif rt in ("d", "dr", "debit", "wdl", "withdrawal", "out") or rt.startswith(("debit", "withdraw")):
                        txn_type = "debit"
                if txn_type is None:
                    txn_type = "debit" if amt_val < 0 else "credit"
                amount_dec = abs(amt_val)

            if amount_dec is None or amount_dec <= 0 or txn_type is None:
                raise ValueError("Could not determine a non-zero debit or credit amount.")

            balance_dec, bal_hint = parse_amount(raw_bal) if raw_bal else (None, None)
            if balance_dec is not None and bal_hint == "debit" and balance_dec > 0:
                balance_dec = -balance_dec
            amount_f = float(round(amount_dec, 2))
            balance_f = float(round(balance_dec, 2)) if balance_dec is not None else None

            clean_desc, merchant = clean_description_and_merchant(raw_desc)
            fingerprint = compute_fingerprint(txn_date, amount_f, txn_type, merchant, raw_ref, raw_desc)

            category, _src, confidence, _rule = categorizer.categorize(merchant, clean_desc, txn_type)

            if fingerprint in existing_fingerprints or fingerprint in seen_in_file:
                duplicate_count += 1
                preview_rows.append(
                    ImportPreviewRow(
                        row_number=row_number,
                        txn_date=txn_date.isoformat(),
                        raw_description=raw_desc[:280],
                        clean_description=clean_desc,
                        merchant=merchant,
                        amount=amount_f,
                        txn_type=txn_type,
                        balance_after=balance_f,
                        reference_no=raw_ref,
                        category=category,
                        category_confidence=confidence,
                        status="duplicate",
                        error="Duplicate transaction detected.",
                    )
                )
            else:
                seen_in_file.add(fingerprint)
                valid_count += 1
                preview_rows.append(
                    ImportPreviewRow(
                        row_number=row_number,
                        txn_date=txn_date.isoformat(),
                        raw_description=raw_desc[:280],
                        clean_description=clean_desc,
                        merchant=merchant,
                        amount=amount_f,
                        txn_type=txn_type,
                        balance_after=balance_f,
                        reference_no=raw_ref,
                        category=category,
                        category_confidence=confidence,
                        status="valid",
                    )
                )
        except ValueError as exc:
            error_count += 1
            err_msg = str(exc)
            errors.append({"row_number": row_number, "error": err_msg, "raw": raw_desc[:120] or raw_date})
            preview_rows.append(
                ImportPreviewRow(
                    row_number=row_number,
                    txn_date=raw_date or None,
                    raw_description=raw_desc[:280],
                    clean_description="",
                    merchant="",
                    status="error",
                    error=err_msg,
                )
            )

    return preview_rows, errors, valid_count, duplicate_count, error_count
