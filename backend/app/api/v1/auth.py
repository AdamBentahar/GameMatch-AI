"""
Authentication API Endpoints.
HTTP routing and session cookie management.
"""

from fastapi import APIRouter, Depends, status, Response
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import get_db
from app.models.user import User
from app.api.deps import get_current_user
from app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    GoogleAuthRequest,
    TokenResponse,
    RefreshTokenRequest,
)
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService
from app.config.settings import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_session_cookie(response: Response, access_token: str) -> None:
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        samesite=settings.SESSION_COOKIE_SAMESITE,
    )


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(data: SignupRequest, response: Response, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    token_res = await service.signup(data)
    _set_session_cookie(response, token_res.access_token)
    return token_res


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    token_res = await service.login(data)
    _set_session_cookie(response, token_res.access_token)
    return token_res


@router.post("/google", response_model=TokenResponse)
async def google_login(data: GoogleAuthRequest, response: Response, db: AsyncSession = Depends(get_db)):
    """
    Sign in or create an account with a verified Google ID Token.
    Validates token signature server-side and establishes a secure GameMatch session.
    """
    service = AuthService(db)
    token_res = await service.authenticate_google(data.credential)
    _set_session_cookie(response, token_res.access_token)
    return token_res


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: RefreshTokenRequest, response: Response, db: AsyncSession = Depends(get_db)):
    service = AuthService(db)
    token_res = await service.refresh(data.refresh_token)
    _set_session_cookie(response, token_res.access_token)
    return token_res


@router.post("/logout")
async def logout(response: Response):
    """
    Log out the user by clearing the application session cookie.
    """
    _clear_session_cookie(response)
    return {"message": "Successfully logged out"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)
