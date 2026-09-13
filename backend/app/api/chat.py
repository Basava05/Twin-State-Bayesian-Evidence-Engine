"""Chat router — AI chat with full RAG pipeline."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from app.core.dependencies import get_current_user
from app.db.models import User
from app.services.rag_service import RAGService

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None   # None = start new session


@router.post("/")
async def chat(body: ChatRequest, current_user: User = Depends(get_current_user)):
    """
    Full RAG pipeline:
    1. Extract food/symptom entities from message
    2. Retrieve evidence from MongoDB
    3. Compute Twin-State statistics
    4. Construct evidence context
    5. LLM generates explanation (never the source of truth)
    6. Return structured response with evidence panel data
    """
    service = RAGService()
    response = await service.chat(
        user_id=current_user.id,
        message=body.message,
        session_id=body.session_id,
    )
    return response


@router.get("/sessions")
async def list_sessions(current_user: User = Depends(get_current_user)):
    """List all chat sessions for this user."""
    from app.db.models import ChatSession
    sessions = await ChatSession.find(
        ChatSession.user_id == current_user.id
    ).sort(-ChatSession.created_at).to_list()
    return {"sessions": [s.model_dump() for s in sessions]}


@router.get("/sessions/{session_id}/messages")
async def get_session_messages(session_id: str, current_user: User = Depends(get_current_user)):
    """Get all messages for a chat session."""
    from app.db.models import ChatMessage
    messages = await ChatMessage.find(
        ChatMessage.session_id == session_id,
        ChatMessage.user_id == current_user.id,
    ).sort(+ChatMessage.created_at).to_list()
    return {"messages": [m.model_dump() for m in messages]}
