"""Authentication API: login, refresh, logout, password reset, profile."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.core.security import (
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.models.identity import Organization, PasswordResetToken, RefreshToken, User
from app.schemas.all import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserProfileResponse,
)
from app.schemas.common import MessageResponse
from app.services.audit import record_audit_event
from app.services.rbac import get_user_roles_and_permissions

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_profile(db: Session, user: User) -> UserProfileResponse:
    org = db.get(Organization, user.organization_id)
    roles, perms = get_user_roles_and_permissions(db, user.id)
    return UserProfileResponse(
        id=user.id,
        organization_id=user.organization_id,
        organization_name=org.name if org else "OPSPILOT",
        email=user.email,
        full_name=user.full_name,
        job_title=user.job_title,
        phone=user.phone,
        theme_preference=user.theme_preference,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        roles=roles,
        permissions=perms,
        last_login_at=user.last_login_at,
    )


def _issue_tokens(db: Session, user: User, request: Request) -> TokenResponse:
    roles, perms = get_user_roles_and_permissions(db, user.id)
    access_token, access_exp = create_access_token(
        subject=user.id,
        org_id=user.organization_id,
        roles=roles,
        permissions=perms,
        token_version=user.token_version,
    )
    refresh_token, refresh_exp = create_refresh_token(
        subject=user.id, org_id=user.organization_id, token_version=user.token_version
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            organization_id=user.organization_id,
            token_hash=hash_token(refresh_token),
            expires_at=refresh_exp,
            user_agent=(request.headers.get("user-agent") or "")[:255],
            ip_address=get_client_ip(request),
        )
    )
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_at=access_exp,
        user=_build_profile(db, user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    ip = get_client_ip(request)
    allowed, retry = rate_limiter.allow(f"auth:login:{ip}", settings.auth_rate_limit_per_minute, 60)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait and try again.",
            headers={"Retry-After": str(retry)},
        )

    email = payload.email.lower().strip()
    user = db.execute(
        select(User).where(User.email == email, User.is_deleted.is_(False))
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > now:
        record_audit_event(
            db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            actor_email=user.email,
            action="AUTH_LOGIN_LOCKED",
            resource_type="user",
            resource_id=user.id,
            outcome="DENIED",
            ip_address=ip,
            user_agent=request.headers.get("user-agent"),
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked due to repeated failed attempts. Try again shortly.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your IT administrator.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=15)
        record_audit_event(
            db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            actor_email=user.email,
            action="AUTH_LOGIN_FAILED",
            resource_type="user",
            resource_id=user.id,
            outcome="FAILURE",
            ip_address=ip,
            user_agent=request.headers.get("user-agent"),
            details={"attempts": user.failed_login_attempts},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    record_audit_event(
        db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        action="AUTH_LOGIN_SUCCESS",
        resource_type="user",
        resource_id=user.id,
        outcome="SUCCESS",
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )
    return _issue_tokens(db, user, request)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    digest = hash_token(payload.refresh_token)
    stored = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == digest)
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if stored is None or stored.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has been revoked.",
        )
    if stored.expires_at.replace(tzinfo=timezone.utc) <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired.",
        )

    user = db.execute(
        select(User).where(
            User.id == decoded["sub"],
            User.organization_id == decoded["org"],
            User.is_deleted.is_(False),
            User.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if user is None or int(decoded.get("ver", 0)) != int(user.token_version):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalidated.",
        )

    # Rotate refresh token
    stored.revoked_at = now
    db.flush()
    return _issue_tokens(db, user, request)


@router.post("/logout", response_model=MessageResponse)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    if payload.refresh_token:
        digest = hash_token(payload.refresh_token)
        stored = db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == digest, RefreshToken.user_id == current_user.id
            )
        ).scalar_one_or_none()
        if stored and stored.revoked_at is None:
            stored.revoked_at = now
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="AUTH_LOGOUT",
        resource_type="user",
        resource_id=current_user.id,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    db.commit()
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserProfileResponse)
def get_me(current_user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    user = db.get(User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return _build_profile(db, user)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)
):
    settings = get_settings()
    email = payload.email.lower().strip()
    user = db.execute(
        select(User).where(User.email == email, User.is_deleted.is_(False))
    ).scalar_one_or_none()

    detail = None
    if user:
        raw_token, digest, expires_at = create_password_reset_token(user.id, user.organization_id)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                organization_id=user.organization_id,
                token_hash=digest,
                expires_at=expires_at,
            )
        )
        record_audit_event(
            db,
            organization_id=user.organization_id,
            actor_user_id=user.id,
            actor_email=user.email,
            action="AUTH_PASSWORD_RESET_REQUESTED",
            resource_type="user",
            resource_id=user.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        if not settings.is_production:
            detail = f"DEV_RESET_TOKEN:{raw_token}"

    # Always return generic message to avoid account enumeration
    return MessageResponse(
        message="If an account with that email exists, a password reset instruction has been generated.",
        detail=detail,
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)
):
    pw_err = validate_password_strength(payload.new_password)
    if pw_err:
        raise HTTPException(status_code=400, detail=pw_err)

    digest = hash_token(payload.token)
    reset_entry = db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == digest)
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if (
        reset_entry is None
        or reset_entry.used_at is not None
        or reset_entry.expires_at.replace(tzinfo=timezone.utc) <= now
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    user = db.get(User, reset_entry.user_id)
    if not user or user.is_deleted:
        raise HTTPException(status_code=400, detail="Invalid password reset token.")

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    user.must_change_password = False
    user.failed_login_attempts = 0
    user.locked_until = None
    reset_entry.used_at = now

    record_audit_event(
        db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        action="AUTH_PASSWORD_RESET_COMPLETED",
        resource_type="user",
        resource_id=user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Password has been reset successfully. Please sign in.")


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pw_err = validate_password_strength(payload.new_password)
    if pw_err:
        raise HTTPException(status_code=400, detail=pw_err)

    user = db.get(User, current_user.id)
    if not user or not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    user.token_version += 1
    record_audit_event(
        db,
        organization_id=user.organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        action="AUTH_PASSWORD_CHANGED",
        resource_type="user",
        resource_id=user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Password updated successfully. Please sign in again.")
