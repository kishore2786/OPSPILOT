"""Notification creation helper with optional real-time WebSocket dispatch."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.operations import Notification
from app.websocket.manager import ws_manager


def create_notification(
    db: Session,
    *,
    organization_id: str,
    title: str,
    message: str,
    category: str = "SYSTEM",
    severity: str = "INFO",
    user_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    broadcast: bool = True,
) -> Notification:
    notif = Notification(
        organization_id=organization_id,
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        severity=severity,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(notif)
    db.flush()
    if broadcast:
        ws_manager.broadcast_sync(
            organization_id,
            "notification.created",
            {
                "id": notif.id,
                "title": notif.title,
                "message": notif.message,
                "category": notif.category,
                "severity": notif.severity,
                "entity_type": notif.entity_type,
                "entity_id": notif.entity_id,
            },
        )
    return notif
