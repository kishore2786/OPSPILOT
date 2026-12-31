"""Audit logging service for security and business events."""
from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.operations import AuditLog


def record_audit_event(
    db: Session,
    *,
    organization_id: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_user_id: Optional[str] = None,
    actor_email: Optional[str] = None,
    outcome: str = "SUCCESS",
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    commit: bool = False,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        actor_email=actor_email,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        ip_address=ip_address,
        user_agent=user_agent[:255] if user_agent else None,
        details_json=json.dumps(details, default=str) if details else None,
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry
