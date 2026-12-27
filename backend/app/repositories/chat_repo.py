"""
Chat Repository.
Database queries and persistence for conversation history and messages.
"""

from typing import List, Optional, Dict, Any
from sqlalchemy import select, update, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.chat import ChatConversation, ChatMessage


class ChatRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_conversations(self, user_id: str, limit: int = 40) -> List[ChatConversation]:
        stmt = (
            select(ChatConversation)
            .where(ChatConversation.user_id == user_id)
            .order_by(ChatConversation.updated_at.desc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def get_conversation(self, conversation_id: str, user_id: str) -> Optional[ChatConversation]:
        stmt = (
            select(ChatConversation)
            .options(selectinload(ChatConversation.messages))
            .where(ChatConversation.id == conversation_id, ChatConversation.user_id == user_id)
        )
        res = await self.session.execute(stmt)
        return res.scalars().first()

    async def create_conversation(
        self,
        user_id: str,
        title: str = "New Game Discovery",
        context_game_id: Optional[str] = None,
    ) -> ChatConversation:
        conversation = ChatConversation(
            user_id=user_id,
            title=title,
            context_game_id=context_game_id,
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation

    async def update_conversation(
        self,
        conversation_id: str,
        user_id: str,
        title: Optional[str] = None,
        spoiler_preference: Optional[str] = None,
        active_game_id: Optional[str] = None,
    ) -> Optional[ChatConversation]:
        convo = await self.get_conversation(conversation_id, user_id)
        if not convo:
            return None
        if title is not None:
            convo.title = title
        if spoiler_preference is not None:
            convo.spoiler_preference = spoiler_preference
        if active_game_id is not None:
            convo.active_game_id = active_game_id
        await self.session.flush()
        return convo

    async def update_title(
        self,
        conversation_id: str,
        user_id: str,
        new_title: str,
    ) -> Optional[ChatConversation]:
        return await self.update_conversation(conversation_id, user_id, title=new_title)

    async def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        convo = await self.get_conversation(conversation_id, user_id)
        if not convo:
            return False
        await self.session.delete(convo)
        await self.session.flush()
        return True

    async def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        structured_games: Optional[List[Dict[str, Any]]] = None,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
        tool_results: Optional[List[Dict[str, Any]]] = None,
    ) -> ChatMessage:
        msg = ChatMessage(
            conversation_id=conversation_id,
            role=role,
            content=content,
            structured_games=structured_games or [],
            tool_calls=tool_calls or [],
            tool_results=tool_results or [],
        )
        self.session.add(msg)
        await self.session.flush()
        return msg

    async def get_messages(self, conversation_id: str, limit: int = 50) -> List[ChatMessage]:
        stmt = (
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()
