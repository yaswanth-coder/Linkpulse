"""FastAPI dependency providers for authentication and authorization."""

import uuid
from typing import Optional

import jwt
from fastapi import Cookie, Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.utils.security import decode_token, hash_token

_bearer_scheme = HTTPBearer(auto_error=False)


def _resolve_user_from_credentials(
    db: Session,
    bearer: Optional[HTTPAuthorizationCredentials],
    access_cookie: Optional[str],
    api_key: Optional[str],
) -> Optional[User]:
    repo = UserRepository(db)

    if api_key:
        record = repo.get_api_key_by_hash(hash_token(api_key.strip()))
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked API key.",
            )
        user = repo.get_by_id(record.user_id)
        if user is None or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account is inactive.")
        return user

    raw_token = bearer.credentials if bearer else access_cookie
    if not raw_token:
        return None

    try:
        payload = decode_token(raw_token, expected_type="access")
        user_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    user = repo.get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def get_optional_current_user(
    db: Session = Depends(get_db),
    bearer: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    access_token: Optional[str] = Cookie(default=None),
    x_api_key: Optional[str] = Header(default=None),
) -> Optional[User]:
    """Return the authenticated User if credentials are provided, otherwise None."""
    return _resolve_user_from_credentials(db, bearer, access_token, x_api_key)


def get_current_user(
    user: Optional[User] = Depends(get_optional_current_user),
) -> User:
    """Require an authenticated active User."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Require an authenticated administrator User."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user
