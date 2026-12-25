"""Authentication, profile, settings, demo mode, and account deletion endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    AIConversationHistory,
    Budget,
    CategoryRule,
    ImportHistory,
    SavingsGoal,
    Subscription,
    Transaction,
    User,
)
from app.schemas import (
    AuthTokenResponse,
    ChangePasswordRequest,
    UserLoginRequest,
    UserOut,
    UserProfileUpdate,
    UserRegisterRequest,
    UserSettingsUpdate,
)
from app.security import (
    create_access_token,
    get_client_ip,
    get_current_user,
    hash_password,
    rate_limiter,
    verify_password,
)
from app.services.categorizer import ensure_default_categories
from app.services.seed_service import clear_demo_data_for_user, load_demo_data_for_user
from app.routers.imports import _delete_pending_file

router = APIRouter(prefix="/auth", tags=["Authentication & Account"])


def _check_auth_rate_limit(request: Request) -> None:
    settings = get_settings()
    ip = get_client_ip(request)
    allowed, retry_after = rate_limiter.check(f"auth:{ip}", limit=settings.rate_limit_auth_per_min)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again shortly.",
            headers={"Retry-After": str(retry_after)},
        )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, request: Request, db: Session = Depends(get_db)):
    _check_auth_rate_limit(request)
    email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        currency=payload.currency,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    ensure_default_categories(db, user.id)

    settings = get_settings()
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut.model_validate(user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)):
    _check_auth_rate_limit(request)
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    settings = get_settings()
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if isinstance(value, str):
            value = value.strip() or None if field != "full_name" else value.strip()
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.put("/settings", response_model=UserOut)
def update_settings(
    payload: UserSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must differ from current password.")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/demo/load")
def load_demo(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = load_demo_data_for_user(db, current_user)
    return result


@router.post("/demo/clear")
def clear_demo(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = clear_demo_data_for_user(db, current_user)
    return {"message": "Demo data removed.", **result}


def _cleanup_user_pending_files(db: Session, user_id: str) -> None:
    pending_ids = [
        row[0]
        for row in db.query(ImportHistory.id).filter(ImportHistory.user_id == user_id).all()
    ]
    for imp_id in pending_ids:
        _delete_pending_file(imp_id)


@router.post("/data/reset")
def reset_financial_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Delete all financial records for the current user while keeping the account."""
    _cleanup_user_pending_files(db, current_user.id)
    db.query(Transaction).filter(Transaction.user_id == current_user.id).delete()
    db.query(Subscription).filter(Subscription.user_id == current_user.id).delete()
    db.query(Budget).filter(Budget.user_id == current_user.id).delete()
    db.query(SavingsGoal).filter(SavingsGoal.user_id == current_user.id).delete()
    db.query(ImportHistory).filter(ImportHistory.user_id == current_user.id).delete()
    db.query(CategoryRule).filter(CategoryRule.user_id == current_user.id).delete()
    db.query(AIConversationHistory).filter(AIConversationHistory.user_id == current_user.id).delete()
    current_user.is_demo_data_loaded = False
    db.commit()
    return {"message": "All financial data has been permanently deleted."}


@router.delete("/account")
def delete_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _cleanup_user_pending_files(db, current_user.id)
    db.delete(current_user)
    db.commit()
    return {"message": "Account and all associated data have been deleted."}
