"""AI Financial Assistant endpoints (Gemini API + privacy-safe local fallback)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AIConversationHistory, User
from app.schemas import AssistantChatRequest, AssistantMessageOut
from app.security import get_current_user
from app.services.gemini_service import SUGGESTED_PROMPTS, generate_assistant_reply

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])


@router.get("/status")
def assistant_status(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    return {
        "gemini_configured": settings.is_gemini_configured,
        "model": settings.gemini_model if settings.is_gemini_configured else "local-analytics-engine",
        "ai_insights_enabled": current_user.ai_insights_enabled,
        "suggested_prompts": SUGGESTED_PROMPTS,
        "privacy_note": (
            "When Gemini is configured, SpendWise AI sends aggregated metrics plus up to 20 active subscriptions, "
            "8 largest debits (date, category, amount, and redacted merchant name), and up to 6 recent chat snippets "
            "with emails/UPI IDs, PAN-like tokens, and 6+ digit numbers masked. Account numbers, bank references, "
            "raw narrations, notes, emails, and credentials are never shared."
        ),
    }


@router.get("/history", response_model=List[AssistantMessageOut])
def get_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    msgs = (
        db.query(AIConversationHistory)
        .filter(AIConversationHistory.user_id == current_user.id)
        .order_by(AIConversationHistory.created_at.asc())
        .limit(100)
        .all()
    )
    return [AssistantMessageOut.model_validate(m) for m in msgs]


@router.post("/chat")
def chat_with_assistant(
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not current_user.ai_insights_enabled:
        raise HTTPException(
            status_code=403,
            detail="AI insights are turned off in your Settings. Re-enable them to use the assistant.",
        )

    user_msg = AIConversationHistory(
        user_id=current_user.id,
        role="user",
        content=payload.message.strip(),
        provider="user",
    )
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    reply_text, provider, model_used = generate_assistant_reply(db, current_user, payload.message.strip())
    assistant_msg = AIConversationHistory(
        user_id=current_user.id,
        role="assistant",
        content=reply_text,
        provider=provider,
        model_used=model_used,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "user_message": AssistantMessageOut.model_validate(user_msg),
        "assistant_message": AssistantMessageOut.model_validate(assistant_msg),
    }


@router.delete("/history")
def clear_history(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    deleted = (
        db.query(AIConversationHistory)
        .filter(AIConversationHistory.user_id == current_user.id)
        .delete()
    )
    db.commit()
    return {"message": "Conversation history cleared.", "deleted_count": deleted}
