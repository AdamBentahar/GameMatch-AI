"""
Chat API Endpoints.
Provides conversation management and streaming SSE chat with GameMatch AI.
Supports both conversational REST routes and direct POST /api/v1/chat streaming.
"""

import uuid
from typing import List, Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user, get_optional_current_user
from app.repositories.chat_repo import ChatRepository
from app.ai.companion_service import CompanionService
from app.schemas.chat import (
    CreateConversationRequest,
    UpdateConversationRequest,
    SendMessageRequest,
    ChatFeedbackRequest,
    ChatConversationResponse,
    ChatConversationDetailResponse,
    ChatMessageResponse,
)

router = APIRouter(prefix="/chat", tags=["AI Game Companion"])


class DirectChatRequest(BaseModel):
    message: Optional[str] = Field(None, max_length=4000)
    content: Optional[str] = Field(None, max_length=4000)
    conversation_id: Optional[str] = None
    active_game_id: Optional[str] = None

    @property
    def text(self) -> str:
        val = self.message or self.content or ""
        return val.strip()


@router.post("", summary="Send message directly to GameMatch AI (streaming SSE)")
async def chat_direct_stream(
    data: DirectChatRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Direct streaming chat endpoint.
    Accepts arbitrary natural language gaming prompts, executes backend tools, and streams SSE.
    """
    msg_text = data.text
    if not msg_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message or content is required.",
        )

    user_id = current_user.id if current_user else None
    repo = ChatRepository(db)
    convo_id = data.conversation_id

    if convo_id:
        if user_id:
            convo = await repo.get_conversation(convo_id, user_id)
            if not convo:
                convo = await repo.create_conversation(user_id=user_id, title=msg_text[:30])
                convo_id = convo.id
    elif user_id:
        convo = await repo.create_conversation(user_id=user_id, title=msg_text[:30])
        convo_id = convo.id
    else:
        convo_id = f"guest_{uuid.uuid4().hex[:12]}"

    service = CompanionService(db, user_id=user_id)
    event_generator = service.stream_conversation(
        conversation_id=convo_id,
        user_message_content=msg_text,
        active_game_id=data.active_game_id,
    )

    return StreamingResponse(
        event_generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations", response_model=List[ChatConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all conversations for the authenticated user."""
    repo = ChatRepository(db)
    convos = await repo.get_conversations(current_user.id)
    return [ChatConversationResponse.model_validate(c) for c in convos]


@router.post("/conversations", response_model=ChatConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    data: CreateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start a new chat conversation."""
    repo = ChatRepository(db)
    convo = await repo.create_conversation(
        user_id=current_user.id,
        title=data.title or "New Game Discovery",
        context_game_id=data.context_game_id,
    )
    await db.commit()
    return ChatConversationResponse.model_validate(convo)


@router.get("/conversations/{conversation_id}", response_model=ChatConversationDetailResponse)
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve a specific conversation with full message history."""
    repo = ChatRepository(db)
    convo = await repo.get_conversation(conversation_id, current_user.id)
    if not convo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return ChatConversationDetailResponse.model_validate(convo)


@router.patch("/conversations/{conversation_id}", response_model=ChatConversationResponse)
async def update_conversation(
    conversation_id: str,
    data: UpdateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a conversation (title, spoiler preference, active game)."""
    repo = ChatRepository(db)
    convo = await repo.update_conversation(
        conversation_id=conversation_id,
        user_id=current_user.id,
        title=data.title,
        spoiler_preference=data.spoiler_preference,
        active_game_id=data.active_game_id,
    )
    if not convo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    await db.commit()
    return ChatConversationResponse.model_validate(convo)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a conversation and its message history."""
    repo = ChatRepository(db)
    deleted = await repo.delete_conversation(conversation_id, current_user.id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    await db.commit()
    return None


@router.post("/conversations/{conversation_id}/messages")
async def send_message_stream(
    conversation_id: str,
    data: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Send a message to the AI Companion and stream the response using Server-Sent Events (SSE).
    Executes required GameMatch tools, performs streaming tokens, and returns structured game cards.
    """
    msg_text = data.text
    if not msg_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message content is required.",
        )

    repo = ChatRepository(db)
    convo = await repo.get_conversation(conversation_id, current_user.id)
    if not convo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    service = CompanionService(db, user_id=current_user.id)
    event_generator = service.stream_conversation(
        conversation_id=conversation_id,
        user_message_content=msg_text,
        active_game_id=data.active_game_id,
    )

    return StreamingResponse(
        event_generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/feedback")
async def record_chat_feedback(
    data: ChatFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Log recommendation feedback (like, dislike, not_interested) from inside chat."""
    service = CompanionService(db, user_id=current_user.id)
    result = await service.tool_executor.execute_tool(
        "record_recommendation_feedback",
        {"game_id": data.game_id, "feedback_type": data.feedback_type},
    )
    return result
