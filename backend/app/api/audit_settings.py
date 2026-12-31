"""Audit Logs, Organization Settings, Users/Roles, and Safe Backups API."""
from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, require_permission
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_password, validate_password_strength
from app.models.identity import Organization, Role, User, UserRole
from app.models.operations import AuditLog
from app.schemas.all import (
    AuditLogOut,
    OrganizationUpdate,
    UserCreateRequest,
    UserPreferencesUpdate,
    UserRoleUpdateRequest,
)
from app.schemas.common import PaginatedResponse
from app.services.audit import record_audit_event
from app.services.rbac import get_user_roles_and_permissions

router = APIRouter(tags=["Audit Logs & Settings"])


# --- Audit Logs ---
@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    search: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    outcome: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: CurrentUser = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
):
    query = select(AuditLog).where(AuditLog.organization_id == current_user.organization_id)
    if search:
        like = f"%{search.strip()}%"
        query = query.where(
            or_(
                AuditLog.actor_email.ilike(like),
                AuditLog.action.ilike(like),
                AuditLog.resource_type.ilike(like),
                AuditLog.resource_id.ilike(like),
            )
        )
    if action:
        query = query.where(AuditLog.action == action)
    if outcome:
        query = query.where(AuditLog.outcome == outcome)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = db.execute(
        query.order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).scalars().all()

    items = []
    for log in rows:
        details = None
        if log.details_json:
            try:
                details = json.loads(log.details_json)
            except Exception:
                details = {"raw": log.details_json}
        items.append(
            AuditLogOut(
                id=log.id,
                actor_email=log.actor_email,
                action=log.action,
                resource_type=log.resource_type,
                resource_id=log.resource_id,
                outcome=log.outcome,
                ip_address=log.ip_address,
                details=details,
                created_at=log.created_at,
            )
        )
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


# --- Organization Settings ---
@router.get("/settings/organization")
def get_organization(
    current_user: CurrentUser = Depends(require_permission("settings:read")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, current_user.organization_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")
    settings = get_settings()
    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "domain": org.domain,
        "industry": org.industry,
        "phone": org.phone,
        "email": org.email,
        "address": org.address,
        "timezone": org.timezone,
        "database_engine": "SQLite (Local Mode)" if settings.is_sqlite else "PostgreSQL (Enterprise)",
        "environment": settings.environment,
        "version": settings.app_version,
    }


@router.patch("/settings/organization")
def update_organization(
    payload: OrganizationUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, current_user.organization_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(org, k, v)
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="ORGANIZATION_UPDATED",
        resource_type="organization",
        resource_id=org.id,
        ip_address=get_client_ip(request),
        details={"fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(org)
    return {"message": "Organization profile updated.", "name": org.name}


@router.patch("/settings/preferences")
def update_my_preferences(
    payload: UserPreferencesUpdate,
    current_user: CurrentUser = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    user = db.get(User, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    data = payload.model_dump(exclude_unset=True)
    if "notification_preferences" in data:
        user.notification_preferences_json = json.dumps(data.pop("notification_preferences"))
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    return {"message": "Preferences saved.", "theme_preference": user.theme_preference}


# --- Users & Roles ---
@router.get("/settings/roles")
def list_roles(
    current_user: CurrentUser = Depends(require_permission("settings:read")),
    db: Session = Depends(get_db),
):
    roles = db.execute(
        select(Role).where(Role.organization_id == current_user.organization_id)
    ).scalars().all()
    return [
        {
            "id": r.id,
            "name": r.name,
            "display_name": r.display_name,
            "description": r.description,
            "is_system": r.is_system,
        }
        for r in roles
    ]


@router.get("/settings/users")
def list_users(
    current_user: CurrentUser = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    users = db.execute(
        select(User).where(
            User.organization_id == current_user.organization_id,
            User.is_deleted.is_(False),
        )
    ).scalars().all()
    out = []
    for u in users:
        roles, _ = get_user_roles_and_permissions(db, u.id)
        out.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "job_title": u.job_title,
                "is_active": u.is_active,
                "roles": roles,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
        )
    return out


@router.post("/settings/users", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    pw_err = validate_password_strength(payload.password)
    if pw_err:
        raise HTTPException(status_code=400, detail=pw_err)

    existing = db.execute(
        select(User).where(
            User.organization_id == current_user.organization_id,
            User.email == payload.email.lower().strip(),
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="User with that email already exists.")

    roles = db.execute(
        select(Role).where(
            Role.organization_id == current_user.organization_id,
            Role.name.in_(payload.role_names),
        )
    ).scalars().all()
    if not roles:
        raise HTTPException(status_code=400, detail="No valid roles provided.")

    user = User(
        organization_id=current_user.organization_id,
        email=payload.email.lower().strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        job_title=payload.job_title,
        must_change_password=True,
    )
    db.add(user)
    db.flush()
    for r in roles:
        db.add(UserRole(user_id=user.id, role_id=r.id))
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="USER_CREATED",
        resource_type="user",
        resource_id=user.email,
        ip_address=get_client_ip(request),
        details={"roles": [r.name for r in roles]},
    )
    db.commit()
    return {"id": user.id, "email": user.email, "roles": [r.name for r in roles]}


@router.patch("/settings/users/{user_id}/roles")
def update_user_roles(
    user_id: str,
    payload: UserRoleUpdateRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    user = db.execute(
        select(User).where(
            User.id == user_id,
            User.organization_id == current_user.organization_id,
            User.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    roles = db.execute(
        select(Role).where(
            Role.organization_id == current_user.organization_id,
            Role.name.in_(payload.role_names),
        )
    ).scalars().all()
    if not roles:
        raise HTTPException(status_code=400, detail="No valid roles provided.")

    existing_links = db.execute(
        select(UserRole).where(UserRole.user_id == user.id)
    ).scalars().all()
    for link in existing_links:
        db.delete(link)
    db.flush()
    for r in roles:
        db.add(UserRole(user_id=user.id, role_id=r.id))
    if payload.is_active is not None:
        user.is_active = payload.is_active
    user.token_version += 1

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="USER_ROLES_CHANGED",
        resource_type="user",
        resource_id=user.email,
        ip_address=get_client_ip(request),
        details={"roles": [r.name for r in roles], "is_active": user.is_active},
    )
    db.commit()
    return {"message": "User roles updated.", "roles": [r.name for r in roles]}


# --- Backups (SQLite file backup / PostgreSQL guidance) ---
@router.get("/settings/backups")
def list_backups(
    current_user: CurrentUser = Depends(require_permission("settings:write")),
):
    settings = get_settings()
    bdir = Path(settings.backup_dir)
    bdir.mkdir(parents=True, exist_ok=True)
    files = sorted(bdir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {
        "engine": "sqlite" if settings.is_sqlite else "postgresql",
        "backups": [
            {
                "filename": f.name,
                "size_bytes": f.stat().st_size,
                "created_at": datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc).isoformat(),
            }
            for f in files
        ],
    }


@router.post("/settings/backups")
def create_backup(
    request: Request,
    current_user: CurrentUser = Depends(require_permission("settings:write")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.is_sqlite:
        raise HTTPException(
            status_code=400,
            detail="Automated file backups are supported for local SQLite. Use pg_dump for PostgreSQL production backups.",
        )

    db_path_str = settings.database_url.replace("sqlite:///", "")
    src = Path(db_path_str).resolve()
    if not src.exists():
        raise HTTPException(status_code=404, detail="SQLite database file not found.")

    bdir = Path(settings.backup_dir).resolve()
    bdir.mkdir(parents=True, exist_ok=True)
    name = f"opspilot_backup_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.db"
    dest = bdir / name
    shutil.copy2(src, dest)

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="DATABASE_BACKUP_CREATED",
        resource_type="backup",
        resource_id=name,
        ip_address=get_client_ip(request),
        commit=True,
    )
    return {"filename": name, "size_bytes": dest.stat().st_size, "message": "Backup created successfully."}
