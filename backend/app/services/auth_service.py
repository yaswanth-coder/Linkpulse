"""Authentication, account management, refresh rotation, and API key service."""

import uuid
from datetime import datetime, timezone
from typing import List, Tuple

import jwt
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import ApiKey, User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ChangePasswordRequest,
    UpdateProfileRequest,
    UserLoginRequest,
    UserRegisterRequest,
)
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    hash_password,
    hash_token,
    verify_password,
)


class AuthService:
    """Service layer for authentication, session rotation, and user settings."""

    def __init__(self, db: Session) -> None:
        self.repo = UserRepository(db)

    def register(self, payload: UserRegisterRequest) -> Tuple[User, str, int, str]:
        existing = self.repo.get_by_email(payload.email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        password_hash = hash_password(payload.password)
        user = self.repo.create(
            name=payload.name,
            email=payload.email,
            password_hash=password_hash,
            role="user",
        )
        access_token, expires_in = create_access_token(str(user.id), user.role)
        refresh_token, refresh_exp = create_refresh_token(str(user.id))
        self.repo.create_refresh_token(user.id, hash_token(refresh_token), refresh_exp)
        return user, access_token, expires_in, refresh_token

    def login(self, payload: UserLoginRequest) -> Tuple[User, str, int, str]:
        user = self.repo.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account has been deactivated.",
            )

        access_token, expires_in = create_access_token(str(user.id), user.role)
        refresh_token, refresh_exp = create_refresh_token(str(user.id))
        self.repo.create_refresh_token(user.id, hash_token(refresh_token), refresh_exp)
        return user, access_token, expires_in, refresh_token

    def refresh_session(self, raw_refresh_token: str) -> Tuple[User, str, int, str]:
        try:
            payload = decode_token(raw_refresh_token, expected_type="refresh")
        except jwt.InvalidTokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token.",
            ) from exc

        token_hash = hash_token(raw_refresh_token)
        stored = self.repo.get_refresh_token(token_hash)
        if stored is None or stored.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked.",
            )

        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired.",
            )

        user = self.repo.get_by_id(uuid.UUID(payload["sub"]))
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is unavailable.",
            )

        self.repo.revoke_refresh_token(stored)
        access_token, expires_in = create_access_token(str(user.id), user.role)
        new_refresh_token, refresh_exp = create_refresh_token(str(user.id))
        self.repo.create_refresh_token(user.id, hash_token(new_refresh_token), refresh_exp)
        return user, access_token, expires_in, new_refresh_token

    def logout(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        stored = self.repo.get_refresh_token(hash_token(raw_refresh_token))
        if stored is not None and stored.revoked_at is None:
            self.repo.revoke_refresh_token(stored)

    def update_profile(self, user: User, payload: UpdateProfileRequest) -> User:
        if payload.name is not None:
            cleaned = payload.name.strip()
            if len(cleaned) < 2:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Name must be at least 2 characters.",
                )
            user.name = cleaned
        if payload.clear_default_expiration:
            user.default_expiration_days = None
        elif payload.default_expiration_days is not None:
            user.default_expiration_days = payload.default_expiration_days
        return self.repo.update(user)

    def change_password(self, user: User, payload: ChangePasswordRequest) -> None:
        if not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )
        user.password_hash = hash_password(payload.new_password)
        self.repo.update(user)
        self.repo.revoke_all_user_refresh_tokens(user.id)

    def delete_account(self, user: User) -> None:
        self.repo.delete(user)

    def create_api_key(self, user: User, payload: ApiKeyCreateRequest) -> ApiKeyCreatedResponse:
        raw_key, prefix, key_hash = generate_api_key()
        api_key = self.repo.create_api_key(user.id, payload.name.strip(), prefix, key_hash)
        return ApiKeyCreatedResponse(
            id=api_key.id,
            name=api_key.name,
            key_prefix=api_key.key_prefix,
            created_at=api_key.created_at,
            revoked_at=api_key.revoked_at,
            raw_key=raw_key,
        )

    def list_api_keys(self, user: User) -> List[ApiKey]:
        return self.repo.list_api_keys(user.id)

    def revoke_api_key(self, user: User, key_id: uuid.UUID) -> ApiKey:
        api_key = self.repo.get_user_api_key(key_id, user.id)
        if api_key is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found.")
        return self.repo.revoke_api_key(api_key)
