"""Authentication, session management, profile settings, and API key routes."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyResponse,
    ChangePasswordRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _is_secure_cookie() -> bool:
    settings = get_settings()
    return bool(settings.COOKIE_SECURE or settings.APP_ENV.lower() == "production")


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str, expires_in: int) -> None:
    settings = get_settings()
    secure = _is_secure_cookie()
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=expires_in,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=secure,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    secure = _is_secure_cookie()
    response.delete_cookie(key="access_token", path="/", secure=secure, samesite=settings.COOKIE_SAMESITE)
    response.delete_cookie(
        key="refresh_token",
        path="/api/v1/auth",
        secure=secure,
        samesite=settings.COOKIE_SAMESITE,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Register a new user account and issue session cookies + access token."""
    service = AuthService(db)
    user, access_token, expires_in, refresh_token = service.register(payload)
    _set_auth_cookies(response, access_token, refresh_token, expires_in)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate an existing user and issue rotated tokens."""
    service = AuthService(db)
    user, access_token, expires_in, refresh_token = service.login(payload)
    _set_auth_cookies(response, access_token, refresh_token, expires_in)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    response: Response,
    refresh_token: Optional[str] = Cookie(default=None),
    db: Session = Depends(get_db),
):
    """Rotate refresh token cookie and return a fresh access token."""
    service = AuthService(db)
    user, access_token, expires_in, new_refresh_token = service.refresh_session(refresh_token or "")
    _set_auth_cookies(response, access_token, new_refresh_token, expires_in)
    return TokenResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    response: Response,
    refresh_token: Optional[str] = Cookie(default=None),
    db: Session = Depends(get_db),
):
    """Revoke refresh token and clear authentication cookies."""
    service = AuthService(db)
    service.logout(refresh_token)
    _clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_profile(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update profile name or default link expiration."""
    service = AuthService(db)
    updated = service.update_profile(current_user, payload)
    return UserResponse.model_validate(updated)


@router.post("/change-password", status_code=status.HTTP_200_OK)
def change_password(
    payload: ChangePasswordRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify current password, update to new password, and revoke existing refresh sessions."""
    service = AuthService(db)
    service.change_password(current_user, payload)
    _clear_auth_cookies(response)
    return {"message": "Password updated successfully. Please sign in again."}


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete the current user account and all owned links."""
    service = AuthService(db)
    service.delete_account(current_user)
    _clear_auth_cookies(response)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/api-keys", response_model=List[ApiKeyResponse])
def list_api_keys(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List API keys belonging to the current user (prefixes only, never raw secrets)."""
    service = AuthService(db)
    return [ApiKeyResponse.model_validate(k) for k in service.list_api_keys(current_user)]


@router.post("/api-keys", response_model=ApiKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: ApiKeyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a new API key and display the raw key once."""
    service = AuthService(db)
    return service.create_api_key(current_user, payload)


@router.delete("/api-keys/{key_id}", response_model=ApiKeyResponse)
def revoke_api_key(
    key_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke an existing API key owned by the current user."""
    service = AuthService(db)
    revoked = service.revoke_api_key(current_user, key_id)
    return ApiKeyResponse.model_validate(revoked)
