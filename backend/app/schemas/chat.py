"""
Chat Schemas for Request and Response serialization.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CreateConversationRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=255)
    context_game_id: Optional[str] = None


class UpdateConversationRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    spoiler_preference: Optional[str] = Field(None, pattern="^(none|minor|full)$")
    active_game_id: Optional[str] = None


class SendMessageRequest(BaseModel):
    content: Optional[str] = Field(None, max_length=4000)
    message: Optional[str] = Field(None, max_length=4000)
    active_game_id: Optional[str] = None

    @property
    def text(self) -> str:
        val = self.content or self.message or ""
        return val.strip()


class ChatFeedbackRequest(BaseModel):
    game_id: str
    feedback_type: str = Field(..., pattern="^(like|dislike|not_interested|dismiss|wishlist_add)$")


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    content: str
    structured_games: Optional[List[Dict[str, Any]]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    created_at: datetime


class ChatConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    context_game_id: Optional[str] = None
    active_game_id: Optional[str] = None
    spoiler_preference: Optional[str] = "none"
    session_intent: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime


class ChatConversationDetailResponse(ChatConversationResponse):
    messages: List[ChatMessageResponse] = []

