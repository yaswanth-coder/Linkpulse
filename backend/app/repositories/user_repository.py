"""User, API key, and refresh token data access repository."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import ApiKey, RefreshToken, User


class UserRepository:
    """Data access methods for users, API keys, and refresh tokens."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(func.lower(User.email) == email.strip().lower())
        return self.db.scalar(stmt)

    def create(self, name: str, email: str, password_hash: str, role: str = "user") -> User:
        user = User(
            name=name,
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update(self, user: User) -> User:
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def delete(self, user: User) -> None:
        self.db.delete(user)
        self.db.commit()

    def list_users(self, limit: int = 50, offset: int = 0) -> List[User]:
        stmt = select(User).order_by(User.created_at.desc()).limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())

    def count_users(self) -> tuple[int, int]:
        total = self.db.scalar(select(func.count(User.id))) or 0
        active = self.db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
        return int(total), int(active)

    def create_refresh_token(self, user_id: uuid.UUID, token_hash: str, expires_at: datetime) -> RefreshToken:
        record = RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_refresh_token(self, token_hash: str) -> Optional[RefreshToken]:
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        return self.db.scalar(stmt)

    def revoke_refresh_token(self, record: RefreshToken) -> None:
        record.revoked_at = datetime.now(timezone.utc)
        self.db.add(record)
        self.db.commit()

    def revoke_all_user_refresh_tokens(self, user_id: uuid.UUID) -> None:
        stmt = select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        now = datetime.now(timezone.utc)
        for token in self.db.scalars(stmt).all():
            token.revoked_at = now
        self.db.commit()

    def create_api_key(self, user_id: uuid.UUID, name: str, key_prefix: str, key_hash: str) -> ApiKey:
        api_key = ApiKey(user_id=user_id, name=name, key_prefix=key_prefix, key_hash=key_hash)
        self.db.add(api_key)
        self.db.commit()
        self.db.refresh(api_key)
        return api_key

    def list_api_keys(self, user_id: uuid.UUID) -> List[ApiKey]:
        stmt = (
            select(ApiKey)
            .where(ApiKey.user_id == user_id)
            .order_by(ApiKey.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())

    def get_api_key_by_hash(self, key_hash: str) -> Optional[ApiKey]:
        stmt = select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked_at.is_(None))
        return self.db.scalar(stmt)

    def get_user_api_key(self, key_id: uuid.UUID, user_id: uuid.UUID) -> Optional[ApiKey]:
        stmt = select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user_id)
        return self.db.scalar(stmt)

    def revoke_api_key(self, api_key: ApiKey) -> ApiKey:
        api_key.revoked_at = datetime.now(timezone.utc)
        self.db.add(api_key)
        self.db.commit()
        self.db.refresh(api_key)
        return api_key
