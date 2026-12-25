"""Automatic transaction categorization engine.

Hierarchy:
1. User-defined / learned CategoryRule substring matching (highest priority).
2. Optional per-user ML classifier (TF-IDF + MultinomialNB) when user has
   sufficient corrected history across multiple categories.
3. Curated merchant & description keyword rules (Indian & global merchants).
4. Safe fallback ("Other").
"""

from __future__ import annotations

import re
from typing import Iterable, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.constants import CATEGORY_KEYWORDS, CATEGORY_NAMES, DEFAULT_CATEGORIES
from app.models import Category, CategoryRule, Transaction


def ensure_default_categories(db: Session, user_id: str) -> None:
    """Seed the 14 default categories for a newly registered user."""
    existing = {
        row[0]
        for row in db.query(Category.name).filter(Category.user_id == user_id).all()
    }
    created = False
    for item in DEFAULT_CATEGORIES:
        if item["name"] not in existing:
            db.add(
                Category(
                    user_id=user_id,
                    name=item["name"],
                    color=item["color"],
                    icon=item["icon"],
                    description=item["description"],
                    is_system=True,
                )
            )
            created = True
    if created:
        db.commit()


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def normalize_merchant_key(merchant: str) -> str:
    """Return a stable lowercase alphanumeric merchant key for rules & matching."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (merchant or "").lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:100]


def _train_user_ml_classifier(user_transactions: Iterable[Transaction]):
    """Build a lightweight TF-IDF + MultinomialNB model from user-corrected rows.

    Returns None when insufficient labeled examples exist.
    """
    texts: List[str] = []
    labels: List[str] = []
    for txn in user_transactions:
        if txn.category_source in ("user", "user_rule") and txn.category in CATEGORY_NAMES:
            feature_text = f"{txn.merchant} {txn.clean_description}".strip()
            if feature_text:
                texts.append(feature_text)
                labels.append(txn.category)

    if len(texts) < 12 or len(set(labels)) < 2:
        return None

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.naive_bayes import MultinomialNB
        from sklearn.pipeline import Pipeline

        pipeline = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=2000)),
                ("clf", MultinomialNB(alpha=0.5)),
            ]
        )
        pipeline.fit(texts, labels)
        return pipeline
    except Exception:
        return None


class CategorizationEngine:
    """Stateful per-user categorizer designed for batch imports & single updates."""

    def __init__(self, rules: List[CategoryRule], ml_model=None) -> None:
        self.rules = sorted(rules, key=lambda r: (-r.priority, -len(r.pattern)))
        self.ml_model = ml_model

    @classmethod
    def for_user(cls, db: Session, user_id: str, enable_ml: bool = True) -> "CategorizationEngine":
        rules = db.query(CategoryRule).filter(CategoryRule.user_id == user_id).all()
        ml_model = None
        if enable_ml:
            corrected = (
                db.query(Transaction)
                .filter(
                    Transaction.user_id == user_id,
                    Transaction.category_source.in_(["user", "user_rule"]),
                )
                .limit(1000)
                .all()
            )
            ml_model = _train_user_ml_classifier(corrected)
        return cls(rules=rules, ml_model=ml_model)

    def categorize(
        self,
        merchant: str,
        description: str,
        txn_type: str = "debit",
    ) -> Tuple[str, str, float, Optional[CategoryRule]]:
        """Return (category, source, confidence, matched_rule)."""
        combined = _normalize_text(f"{merchant} {description}")
        merchant_norm = _normalize_text(merchant)

        # 1. User-defined or learned rules
        for rule in self.rules:
            pattern = _normalize_text(rule.pattern)
            if pattern and (pattern in merchant_norm or pattern in combined):
                return rule.category, "user_rule", 0.96, rule

        # 2. Credit heuristics when not matched by user rule
        if txn_type == "credit":
            for kw in ("salary", "payroll", "stipend", "bonus", "dividend", "interest"):
                if kw in combined:
                    return "Other", "keyword", 0.85, None
            for kw in ("refund", "cashback", "reversal"):
                if kw in combined:
                    return "Shopping", "keyword", 0.65, None
            for kw in ("neft", "imps", "rtgs", "upi", "transfer"):
                if kw in combined:
                    return "Transfers", "keyword", 0.72, None

        # 3. Curated merchant & description keyword scoring
        best_category: Optional[str] = None
        best_score = 0.0
        for category, keywords in CATEGORY_KEYWORDS.items():
            score = 0.0
            for kw in keywords:
                if kw in merchant_norm:
                    score += 2.0 + min(len(kw) / 10.0, 1.0)
                elif kw in combined:
                    score += 1.0 + min(len(kw) / 12.0, 0.8)
            if score > best_score:
                best_score = score
                best_category = category

        if best_category and best_score >= 1.0:
            confidence = min(0.93, 0.62 + 0.1 * best_score)
            return best_category, "keyword", round(confidence, 2), None

        # 4. User-trained ML model fallback (only when confident enough)
        if self.ml_model is not None and combined:
            try:
                probs = self.ml_model.predict_proba([combined])[0]
                best_idx = int(probs.argmax())
                conf = float(probs[best_idx])
                if conf >= 0.45:
                    pred_label = str(self.ml_model.classes_[best_idx])
                    return pred_label, "ml", round(conf, 2), None
            except Exception:
                pass

        return "Other", "default", 0.35, None


def categorize_transaction(
    db: Session,
    user_id: str,
    merchant: str,
    description: str,
    txn_type: str = "debit",
) -> Tuple[str, str, float]:
    """Convenience single-transaction categorization that updates rule match counts."""
    engine = CategorizationEngine.for_user(db, user_id, enable_ml=True)
    category, source, confidence, matched_rule = engine.categorize(merchant, description, txn_type)
    if matched_rule is not None:
        matched_rule.match_count = (matched_rule.match_count or 0) + 1
    return category, source, confidence


def learn_rule_from_correction(
    db: Session,
    user_id: str,
    merchant: str,
    category: str,
    source: str = "learned",
    priority: int = 120,
) -> Optional[CategoryRule]:
    """Persist a merchant-to-category mapping rule for future auto-categorization."""
    pattern = normalize_merchant_key(merchant)
    if len(pattern) < 2 or pattern in ("unknown", "merchant", "payment", "transfer", "upi"):
        return None

    rule = (
        db.query(CategoryRule)
        .filter(CategoryRule.user_id == user_id, CategoryRule.pattern == pattern)
        .first()
    )
    if rule:
        rule.category = category
        rule.source = source
        rule.priority = max(rule.priority, priority)
    else:
        rule = CategoryRule(
            user_id=user_id,
            pattern=pattern,
            category=category,
            priority=priority,
            match_count=1,
            source=source,
        )
        db.add(rule)
    return rule
