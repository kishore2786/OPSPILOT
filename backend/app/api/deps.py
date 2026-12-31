"""Shared FastAPI dependencies: authentication, RBAC, and tenant isolation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.identity import User
from app.services.rbac import get_user_roles_and_permissions

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    id: str
    organization_id: str
    email: str
    full_name: str
    roles: List[str]
    permissions: List[str]
    must_change_password: bool

    def has_permission(self, permission: str) -> bool:
        return "ADMIN" in self.roles or permission in self.permissions


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = credentials.credentials
    try:
        payload = decode_token(token, expected_type="access")
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    org_id = payload.get("org")
    token_ver = payload.get("ver")

    user = db.execute(
        select(User).where(
            User.id == user_id,
            User.organization_id == org_id,
            User.is_deleted.is_(False),
        )
    ).scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or no longer exists.",
        )

    if token_ver is not None and int(token_ver) != int(user.token_version):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been invalidated. Please sign in again.",
        )

    roles, perms = get_user_roles_and_permissions(db, user.id)
    return CurrentUser(
        id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        full_name=user.full_name,
        roles=roles,
        permissions=perms,
        must_change_password=user.must_change_password,
    )


def require_permission(permission: str) -> Callable[[CurrentUser], CurrentUser]:
    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.has_permission(permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Required: {permission}",
            )
        return user

    return _checker


def require_role(*allowed_roles: str) -> Callable[[CurrentUser], CurrentUser]:
    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not any(r in allowed_roles for r in user.roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient role. Allowed: {', '.join(allowed_roles)}",
            )
        return user

    return _checker


def get_idempotency_key(
    x_idempotency_key: Optional[str] = Header(default=None, alias="X-Idempotency-Key")
) -> Optional[str]:
    if x_idempotency_key and len(x_idempotency_key) <= 128:
        return x_idempotency_key.strip()
    return None
