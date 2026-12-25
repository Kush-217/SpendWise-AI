# SpendWise AI — Data Science & Algorithm Methodology

This document explains the exact statistical, heuristic, and machine learning algorithms currently implemented in SpendWise AI. No accuracy percentages are claimed here because no labeled real-world benchmark dataset has been evaluated.

---

## 1. Data Preprocessing (`csv_parser.py`)

- **Problem**: Indian bank statements vary in encoding, metadata preambles, date formats, currency formatting, and verbose narration strings (`UPI/REF/VPA/BANK`).
- **Inputs**: Raw CSV bytes (`<= MAX_UPLOAD_MB`, `<= MAX_CSV_ROWS`).
- **Processing steps**:
  1. Reject empty payloads, null bytes (`\x00`), or files with `>5%` binary control characters.
  2. Decode UTF-8 BOM / UTF-8, falling back to `charset-normalizer` / Latin-1.
  3. Sniff delimiter (`,`, `;`, `\t`, `|`) across the first 40 lines.
  4. Score the first 30 non-empty rows against `CSV_COLUMN_ALIASES` (`+3` exact match, `+1` partial keyword match) to locate the real header row past bank metadata preambles.
  5. Normalize header names (strip BOM, collapse spaces around `/` and parentheses).
  6. Parse dates across 17 Indian & ISO formats (day-first prioritized: `DD/MM/YYYY`, `DD-MM-YY`, `DD Mon YYYY`, `YYYY-MM-DD`, etc.).
  7. Parse monetary amounts stripping `₹`, `Rs.`, `INR`, `$`, `€`, `£`, Indian lakh commas (`1,25,000.50`), accounting parentheses `(500.00)`, and trailing `Cr`/`Dr` hints using `Decimal` arithmetic.
  8. Extract readable merchant names by removing rail prefixes (`UPI`, `NEFT`, `IMPS`, `RTGS`, `POS`, `ACH`), numeric references (`>=6` digits), IFSC codes, VPA suffixes (`@okicici`, `@ybl`, `@paytm`), and card masks (`XX1234`).
  9. Generate a deterministic SHA-256 fingerprint: `sha256(date|amount:.2f|txn_type|norm_merchant|norm_ref_or_desc)`.
- **Outputs**: Classified `ImportPreviewRow` records (`valid`, `duplicate`, or `error`) plus explicit row error logs.
- **Limitations**: Unquoted numbers containing commas (malformed CSVs) cannot be reconstructed reliably; PDF bank statements are not parsed.

---

## 2. Transaction Categorization (`categorizer.py`)

- **Problem**: Map messy transaction narrations into 14 personal finance categories.
- **Inputs**: `merchant`, `clean_description`, `txn_type`, user's `CategoryRule` rows, and user-corrected historical transactions.
- **4-Stage Hierarchy**:
  1. **User rules (`user_rule`, confidence `0.96`)**: Substring match against rules ordered by `(-priority, -len(pattern))`.
  2. **Credit heuristics (`keyword`, confidence `0.65–0.85`)**: Identifies salary/payroll/interest (`Other`), refunds/cashback (`Shopping`), or NEFT/IMPS/UPI credits (`Transfers`).
  3. **Curated keyword scoring (`keyword`, confidence `0.62–0.93`)**: Scores every category in `CATEGORY_KEYWORDS`. Merchant matches score `2.0 + min(len(kw)/10, 1.0)`; narration matches score `1.0 + min(len(kw)/12, 0.8)`.
  4. **Optional per-user ML fallback (`ml`)**: Trains a `TfidfVectorizer(ngram_range=(1,2), max_features=2000)` + `MultinomialNB(alpha=0.5)` pipeline once a user has `>= 12` manually corrected transactions across `>= 2` categories. Used only when predicted probability `>= 0.45`.
  5. **Fallback (`default`, confidence `0.35`)**: Assigns `"Other"`.
- **Example**: `"UPI/SWIGGY/DINNER"` → merchant `"Swiggy"` matches `"swiggy"` in `Food & Dining` (`score = 2.6`, `confidence = 0.88`).
- **Limitations**: Cold-start users rely purely on static keyword rules until corrections accumulate; ambiguous multi-purpose merchants (e.g., Amazon electronics vs groceries) may need manual rules.

---

## 3. Merchant Similarity Matching (`subscription_detector.py`)

- **Problem**: Group minor narration variations (`NETFLIX.COM`, `NETFLIX INDIA`) belonging to the same recurring vendor.
- **Processing steps**:
  1. Normalize merchant text to lowercase alphanumeric tokens and strip noise words (`india`, `pvt`, `ltd`, `com`, `in`, `co`, `bill`, `pay`, `payment`, `online`, `sub/subs`, `monthly`, `recurring`).
  2. Assign a transaction to an existing cluster if: exact key match, substring containment (both keys `>= 4` chars), or `difflib.SequenceMatcher.ratio() >= 0.84`.
  3. Retain clusters with `>= 2` transactions.
- **Limitations**: Short/generic merchant keys (`< 2` chars) are skipped; overly broad shared prefixes (`>= 4` chars) could merge distinct sub-brands if unnormalized.

---

## 4. Subscription Interval Detection (`subscription_detector.py`)

- **Problem**: Distinguish genuine recurring billing schedules from sporadic repeat purchases.
- **Inputs**: Chronologically sorted debit transactions within each merchant cluster (same-day charges deduplicated).
- **Interval Ranges**:
  - `weekly`: 5–9 days (target 7)
  - `monthly`: 25–36 days (target 30)
  - `quarterly`: 82–100 days (target 91)
  - `yearly`: 350–380 days (target 365)
- **Regularity Score**: Using median interval, `ratio = in_range / len(intervals)`, `spread = mean(|iv - target| / target)`, `interval_score = clamp(ratio * (1 - min(spread, 0.5)), 0, 1)`. Clusters with `interval_score < 0.45` are rejected.
- **Amount Stability (Coefficient of Variation)**: `CV = std(amounts) / mean(amounts)`. Threshold is `<= 0.08` for variable retail/food categories (`Food & Dining`, `Shopping`, `Travel`, `Transportation`, `Transfers`; also requires `>= 3` occurrences) and `<= 0.22` for other categories (e.g., utilities).
- **Annual Cost**: `amount * {weekly: 52, monthly: 12, quarterly: 4, yearly: 1}`.

---

## 5. Subscription Confidence Scoring (`subscription_detector.py`)

- **Formula**:
  - `amount_score = clamp(1.0 - CV * 2.5, 0, 1)`
  - `occurrence_bonus = min(0.15, (n - 2) * 0.05)`
  - `confidence = round(min(0.99, 0.45 * interval_score + 0.40 * amount_score + occurrence_bonus + 0.05), 2)`
- **Acceptance threshold**: `confidence >= 0.55`.
- **Example**: 3 monthly Netflix payments of ₹649 on Aug 5, Sep 5, Oct 5 → intervals `[31, 30]`, `interval_score ≈ 0.98`, `CV = 0`, `amount_score = 1.0`, `occurrence_bonus = 0.05`, `confidence = 0.94`.
- **Limitations**: Recurring rent, SIPs, and utility bills also satisfy interval + stability criteria and appear in the recurring tracker until confirmed/categorized by the user. SpendWise AI never cancels any real-world subscription.

---

## 6 & 7. Ridge Regression + EWMA Spending Forecasting (`ml_engine.py`)

- **Problem**: Estimate next month's total expenditure along with an honest uncertainty range.
- **Inputs**: Historical debit totals grouped by `YYYY-MM`.
- **Fallback Ladder**:
  - `0` months → `0.0` (`insufficient_data`)
  - `1` month → `values[0]` with `±25%` band (`single_month_baseline`, confidence `0.35`)
  - `2` months → `0.4 * m0 + 0.6 * m1` with `±max(0.6 * |m1-m0|, 0.18 * est)` (`weighted_moving_average`, confidence `0.48`)
  - `>= 3` months → **Ridge Regression + EWMA Blend** (`ridge_regression_ewma_blend`):
    - **Ridge Regression**: `sklearn.linear_model.Ridge(alpha=1.0)` fit on `x = [0, 1, ..., n-1]` predicting `x = n`. L2 regularization dampens noisy slope extrapolation on short series.
    - **EWMA**: `pandas.Series(values).ewm(span=min(4, n), adjust=False).mean().iloc[-1]`, weighting recent months higher than older months.
    - **Blend**: `max(0.0, 0.55 * ridge_pred + 0.45 * ewma_pred)`.
    - **80% Approximate Band**: `half_band = max(1.28 * resid_std, 0.08 * blended)` where `resid_std` is sample residual std (`ddof=1`).
    - **Confidence Score**: `clamp(0.45 * min(1, n/8) + 0.55 * clamp(1 - 0.8 * (resid_std/mean), 0.2, 1), 0.3, 0.9)`. Labels: `high` (`>=0.72`), `medium` (`>=0.52`), `low` (`<0.52`).
- **Category Breakdown Forecast**: Simple average of the last 3 months per category (top 6).
- **Limitations**: Does not model annual seasonality (festivals, annual insurance renewals), income changes, or partial current-month truncation. Always presented as a statistical estimate, not a guarantee.

---

## 8 & 9. Anomaly Detection: Modified Z-Score (MAD) + Isolation Forest (`ml_engine.py`)

- **Problem**: Flag unusually large or atypical debit transactions with human-readable explanations.
- **Inputs**: All debit transactions for the user (minimum 5 transactions required). Dismissed rows (`anomaly_dismissed=True`) are preserved and skipped.
- **Method A — Modified Z-Score (MAD)**:
  - Robust to outliers unlike mean/std Z-score.
  - Per category (`>= 3` samples): `mod_z = 0.6745 * (amount - median) / MAD`. Flags when `mod_z >= 3.5` and `amount > 2.2 * median` (or `MAD == 0` and `amount > 2.8 * median`).
  - Global fallback (excluding `Rent` and `Investments`): flags when `mod_z >= 4.5` and `amount > 4.0 * global_median`.
- **Method B — Isolation Forest** (`>= 12` debit transactions):
  - `sklearn.ensemble.IsolationForest(contamination=0.06, random_state=42, n_estimators=100)`.
  - Feature vector per transaction: `[log1p(amount), amount / cat_median, weekday, day_of_month]`.
  - Flags only upward spikes (`amount > 2.0 * global_median`, excluding `Rent`/`Investments`) to avoid noisy alerts on small coffees.
- **Example**: Typical Food & Dining orders `[420, 550, 680, 720, 850]` (median `680`, MAD `130`). A `₹7,850` order yields `mod_z = 0.6745 * (7850 - 680) / 130 ≈ 37.2` → flagged as ~`11.5x` typical Food & Dining spend.
- **Limitations**: Fixed `contamination=0.06` assumes ~6% anomalies in larger datasets; legitimate one-off travel/electronics purchases may trigger alerts until dismissed by the user.

---

## 10. Prediction & Analytics Limitations Summary

- Historical transaction volume governs reliability; partial current months skew monthly totals downward until month-end.
- No macroeconomic, inflation, or upcoming bill-calendar integration is blended into Ridge/EWMA yet.
- All projections and alerts are informational only and are never financial advice.
