"""Pydantic v2 request and response schemas for SpendWise AI."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Auth / User / Profile / Settings
# ---------------------------------------------------------------------------

class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    currency: str = Field(default="INR", pattern="^(INR|USD|EUR|GBP)$")

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not any(ch.isalpha() for ch in v) or not any(ch.isdigit() for ch in v):
            raise ValueError("Password must include at least one letter and one number.")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=32)
    occupation: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=1000)
    monthly_income_target: Optional[float] = Field(default=None, ge=0)


class UserSettingsUpdate(BaseModel):
    currency: Optional[str] = Field(default=None, pattern="^(INR|USD|EUR|GBP)$")
    theme_preference: Optional[Literal["light", "dark"]] = None
    ai_insights_enabled: Optional[bool] = None
    budget_alert_threshold: Optional[int] = Field(default=None, ge=10, le=100)
    email_notifications: Optional[bool] = None
    timezone: Optional[str] = Field(default=None, max_length=64)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        if not any(ch.isalpha() for ch in v) or not any(ch.isdigit() for ch in v):
            raise ValueError("New password must include at least one letter and one number.")
        return v


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    currency: str
    monthly_income_target: Optional[float] = None
    theme_preference: str
    ai_insights_enabled: bool
    budget_alert_threshold: int
    email_notifications: bool
    timezone: str
    phone: Optional[str] = None
    occupation: Optional[str] = None
    bio: Optional[str] = None
    is_demo_data_loaded: bool
    created_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


# ---------------------------------------------------------------------------
# Categories & Rules
# ---------------------------------------------------------------------------

class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    color: str
    icon: str
    description: Optional[str] = None
    is_system: bool


class CategoryRuleCreate(BaseModel):
    pattern: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=2, max_length=80)
    priority: int = Field(default=100, ge=1, le=1000)


class CategoryRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    pattern: str
    category: str
    priority: int
    match_count: int
    source: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

class TransactionCreate(BaseModel):
    txn_date: date
    description: str = Field(min_length=1, max_length=500)
    merchant: Optional[str] = Field(default=None, max_length=160)
    amount: float = Field(gt=0)
    txn_type: Literal["debit", "credit"]
    category: Optional[str] = Field(default=None, max_length=80)
    balance_after: Optional[float] = None
    reference_no: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=1000)
    save_rule: bool = False


class TransactionUpdate(BaseModel):
    txn_date: Optional[date] = None
    description: Optional[str] = Field(default=None, min_length=1, max_length=500)
    merchant: Optional[str] = Field(default=None, max_length=160)
    amount: Optional[float] = Field(default=None, gt=0)
    txn_type: Optional[Literal["debit", "credit"]] = None
    category: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=1000)
    save_rule: bool = False


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    txn_date: date
    raw_description: str
    clean_description: str
    merchant: str
    amount: float
    txn_type: str
    balance_after: Optional[float] = None
    reference_no: Optional[str] = None
    category: str
    category_source: str
    category_confidence: float
    is_recurring: bool
    is_anomaly: bool
    anomaly_score: Optional[float] = None
    anomaly_reason: Optional[str] = None
    anomaly_dismissed: bool
    is_demo: bool
    notes: Optional[str] = None
    import_id: Optional[str] = None
    created_at: datetime


class TransactionListResponse(BaseModel):
    items: List[TransactionOut]
    total: int
    page: int
    page_size: int
    total_pages: int
    total_debits: float
    total_credits: float


class BulkCategorizeRequest(BaseModel):
    transaction_ids: List[str] = Field(min_length=1, max_length=500)
    category: str = Field(min_length=2, max_length=80)
    save_rule: bool = False


# ---------------------------------------------------------------------------
# CSV Imports
# ---------------------------------------------------------------------------

class ColumnMapping(BaseModel):
    date: Optional[str] = None
    description: Optional[str] = None
    debit: Optional[str] = None
    credit: Optional[str] = None
    amount: Optional[str] = None
    type: Optional[str] = None
    balance: Optional[str] = None
    reference: Optional[str] = None


class ImportPreviewRow(BaseModel):
    row_number: int
    txn_date: Optional[str] = None
    raw_description: str
    clean_description: str
    merchant: str
    amount: Optional[float] = None
    txn_type: Optional[str] = None
    balance_after: Optional[float] = None
    reference_no: Optional[str] = None
    category: str = "Other"
    category_confidence: float = 0.5
    status: Literal["valid", "duplicate", "error"]
    error: Optional[str] = None


class ImportPreviewResponse(BaseModel):
    import_id: str
    filename: str
    bank_label: Optional[str] = None
    headers: List[str]
    detected_mapping: ColumnMapping
    total_rows: int
    valid_count: int
    duplicate_count: int
    error_count: int
    preview_rows: List[ImportPreviewRow]
    errors: List[Dict[str, Any]]
    file_already_imported: bool = False


class ImportConfirmRequest(BaseModel):
    mapping: Optional[ColumnMapping] = None
    skip_duplicates: bool = True
    bank_label: Optional[str] = Field(default=None, max_length=80)


class ImportRemapRequest(BaseModel):
    mapping: ColumnMapping


class ImportHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    bank_label: Optional[str] = None
    status: str
    total_rows: int
    imported_count: int
    duplicate_count: int
    error_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Subscriptions
# ---------------------------------------------------------------------------

class SubscriptionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    merchant: str = Field(min_length=1, max_length=160)
    amount: float = Field(gt=0)
    frequency: Literal["weekly", "monthly", "quarterly", "yearly"] = "monthly"
    last_payment_date: Optional[date] = None
    next_payment_date: Optional[date] = None
    category: str = Field(default="Subscriptions", max_length=80)
    status: Literal["active", "paused", "cancelled"] = "active"
    notes: Optional[str] = Field(default=None, max_length=1000)


class SubscriptionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    merchant: Optional[str] = Field(default=None, min_length=1, max_length=160)
    amount: Optional[float] = Field(default=None, gt=0)
    frequency: Optional[Literal["weekly", "monthly", "quarterly", "yearly"]] = None
    last_payment_date: Optional[date] = None
    next_payment_date: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=80)
    status: Optional[Literal["active", "paused", "cancelled"]] = None
    is_confirmed: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    merchant: str
    amount: float
    frequency: str
    last_payment_date: Optional[date] = None
    next_payment_date: Optional[date] = None
    annual_cost: float
    category: str
    origin: str
    is_confirmed: bool
    status: str
    confidence: float
    occurrence_count: int
    notes: Optional[str] = None
    is_demo: bool
    created_at: datetime


# ---------------------------------------------------------------------------
# Budgets & Savings Goals
# ---------------------------------------------------------------------------

class BudgetUpsertRequest(BaseModel):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    category: str = Field(min_length=2, max_length=80)
    limit_amount: float = Field(gt=0)
    alert_threshold: int = Field(default=80, ge=10, le=100)
    notes: Optional[str] = Field(default=None, max_length=240)


class BudgetStatusOut(BaseModel):
    id: str
    month: str
    category: str
    limit_amount: float
    spent_amount: float
    remaining_amount: float
    utilization_pct: float
    projected_spend: float
    projected_exceed: bool
    alert_level: Literal["ok", "warning", "exceeded"]
    alert_threshold: int
    notes: Optional[str] = None


class SavingsGoalCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    target_amount: float = Field(gt=0)
    current_amount: float = Field(default=0, ge=0)
    monthly_target: Optional[float] = Field(default=None, ge=0)
    target_date: Optional[date] = None
    category: str = Field(default="General", max_length=60)
    notes: Optional[str] = Field(default=None, max_length=1000)


class SavingsGoalUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=160)
    target_amount: Optional[float] = Field(default=None, gt=0)
    current_amount: Optional[float] = Field(default=None, ge=0)
    monthly_target: Optional[float] = Field(default=None, ge=0)
    target_date: Optional[date] = None
    category: Optional[str] = Field(default=None, max_length=60)
    status: Optional[Literal["active", "completed", "paused"]] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class SavingsContributeRequest(BaseModel):
    amount: float = Field(gt=0)


class SavingsGoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    target_amount: float
    current_amount: float
    monthly_target: Optional[float] = None
    target_date: Optional[date] = None
    category: str
    status: str
    notes: Optional[str] = None
    is_demo: bool
    progress_pct: float = 0.0
    remaining_amount: float = 0.0
    created_at: datetime


# ---------------------------------------------------------------------------
# AI Financial Assistant
# ---------------------------------------------------------------------------

class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AssistantMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    provider: str
    model_used: Optional[str] = None
    created_at: datetime
