"""
Authentication Service.
Handles user registration, login verification, token generation, and profile management.
"""

from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.user_repo import UserRepository
from app.schemas.auth import SignupRequest, LoginRequest, TokenResponse
from app.schemas.user import UserResponse
from app.utils.google_auth import verify_google_id_token
from app.utils.security import hash_password, verify_password, create_access_token, create_refresh_token, decode_token
from app.middleware.error_handler import APIError
from app.config.settings import settings


class AuthService:
    def __init__(self, session: AsyncSession):
        self.user_repo = UserRepository(session)

    async def signup(self, data: SignupRequest) -> TokenResponse:
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise APIError(
                code="EMAIL_ALREADY_EXISTS",
                message="An account with this email already exists.",
                status_code=400,
            )

        hashed_pw = hash_password(data.password)
        user = await self.user_repo.create(
            email=data.email,
            password_hash=hashed_pw,
            display_name=data.display_name,
        )

        access_token = create_access_token(user.id, {"email": user.email, "is_admin": user.is_admin})
        refresh_token = create_refresh_token(user.id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    async def login(self, data: LoginRequest) -> TokenResponse:
        user = await self.user_repo.get_by_email(data.email)
        if not user or not verify_password(data.password, user.password_hash):
            raise APIError(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
                status_code=401,
            )

        if not user.is_active:
            raise APIError(
                code="ACCOUNT_DISABLED",
                message="This user account has been disabled.",
                status_code=403,
            )

        access_token = create_access_token(user.id, {"email": user.email, "is_admin": user.is_admin})
        refresh_token = create_refresh_token(user.id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    async def refresh(self, refresh_token_str: str) -> TokenResponse:
        payload = decode_token(refresh_token_str)
        if not payload or payload.get("type") != "refresh":
            raise APIError(
                code="INVALID_REFRESH_TOKEN",
                message="The provided refresh token is invalid or expired.",
                status_code=401,
            )

        user_id = payload.get("sub")
        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise APIError(
                code="USER_NOT_FOUND",
                message="User associated with token not found or inactive.",
                status_code=401,
            )

        new_access = create_access_token(user.id, {"email": user.email, "is_admin": user.is_admin})
        new_refresh = create_refresh_token(user.id)

        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    async def get_current_user_profile(self, user_id: str) -> UserResponse:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise APIError(
                code="USER_NOT_FOUND",
                message="User profile not found.",
                status_code=404,
            )
        return UserResponse.model_validate(user)

    async def authenticate_google(self, id_token: str) -> TokenResponse:
        verified = await verify_google_id_token(id_token)
        google_sub = verified["sub"]
        google_email = verified["email"]
        google_name = verified["name"]
        google_picture = verified.get("picture")

        # 1. Check if user identity already exists by Google sub
        user = await self.user_repo.get_by_identity(provider="google", provider_user_id=google_sub)

        if not user:
            # 2. Check if a user with this email already exists (Account Linking)
            user = await self.user_repo.get_by_email(google_email)
            if user:
                # Link existing user to Google identity
                await self.user_repo.add_identity(
                    user_id=user.id,
                    provider="google",
                    provider_user_id=google_sub,
                    provider_email=google_email,
                )
                if not user.avatar_url and google_picture:
                    user.avatar_url = google_picture
            else:
                # 3. Create new user and link Google identity
                user = await self.user_repo.create(
                    email=google_email,
                    display_name=google_name,
                    avatar_url=google_picture,
                )
                await self.user_repo.add_identity(
                    user_id=user.id,
                    provider="google",
                    provider_user_id=google_sub,
                    provider_email=google_email,
                )

        if not user.is_active:
            raise APIError(
                code="ACCOUNT_DISABLED",
                message="This user account has been disabled.",
                status_code=403,
            )

        await self.user_repo.update_last_login(user.id)

        access_token = create_access_token(user.id, {"email": user.email, "is_admin": user.is_admin})
        refresh_token = create_refresh_token(user.id)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )
