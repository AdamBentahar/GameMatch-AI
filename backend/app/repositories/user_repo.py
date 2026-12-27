"""
User Database Repository.
Strict database access only - no recommendation/business logic.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.models.user_identity import UserIdentity


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, user_id: str) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email.lower())
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_by_identity(self, provider: str, provider_user_id: str) -> Optional[User]:
        stmt = (
            select(User)
            .join(UserIdentity, UserIdentity.user_id == User.id)
            .where(UserIdentity.provider == provider, UserIdentity.provider_user_id == provider_user_id)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def add_identity(
        self,
        user_id: str,
        provider: str,
        provider_user_id: str,
        provider_email: Optional[str] = None,
    ) -> UserIdentity:
        # Check if already exists
        stmt = select(UserIdentity).where(
            UserIdentity.provider == provider,
            UserIdentity.provider_user_id == provider_user_id
        )
        existing = (await self.session.execute(stmt)).scalars().first()
        if existing:
            return existing

        identity = UserIdentity(
            user_id=user_id,
            provider=provider,
            provider_user_id=provider_user_id,
            provider_email=provider_email.lower() if provider_email else None,
        )
        self.session.add(identity)
        await self.session.flush()
        return identity

    async def create(
        self,
        email: str,
        password_hash: Optional[str] = None,
        display_name: str = "",
        avatar_url: Optional[str] = None,
        subscription_tier: str = "free",
        is_admin: bool = False,
    ) -> User:
        user = User(
            email=email.lower(),
            password_hash=password_hash or "!oauth_google_no_password",
            display_name=display_name or email.split("@")[0],
            avatar_url=avatar_url,
            subscription_tier=subscription_tier,
            is_admin=is_admin,
            onboarding_completed=False,
            last_login_at=datetime.now(timezone.utc),
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def update_last_login(self, user_id: str) -> None:
        user = await self.get_by_id(user_id)
        if user:
            user.last_login_at = datetime.now(timezone.utc)
            await self.session.flush()

    async def update_preference_vector(
        self,
        user_id: str,
        preference_vector: Dict[str, float],
        mark_onboarded: bool = True,
    ) -> Optional[User]:
        user = await self.get_by_id(user_id)
        if not user:
            return None
        user.preference_vector = preference_vector
        if mark_onboarded:
            user.onboarding_completed = True
        await self.session.flush()
        return user

    async def update_custom_weights(
        self,
        user_id: str,
        custom_weights: Dict[str, float],
    ) -> Optional[User]:
        user = await self.get_by_id(user_id)
        if not user:
            return None
        user.custom_dimension_weights = custom_weights
        await self.session.flush()
        return user

    async def update_profile(
        self,
        user_id: str,
        display_name: Optional[str] = None,
        steam_id: Optional[str] = None,
    ) -> Optional[User]:
        user = await self.get_by_id(user_id)
        if not user:
            return None
        if display_name is not None:
            user.display_name = display_name
        if steam_id is not None:
            user.steam_id = steam_id
        await self.session.flush()
        return user
