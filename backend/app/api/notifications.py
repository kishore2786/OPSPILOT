"""In-app notifications API with reminder scanning."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_permission
from app.core.database import get_db
from app.models.assets import Asset, SoftwareLicense
from app.models.operations import Notification
from app.schemas.all import NotificationOut
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: CurrentUser = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    query = select(Notification).where(
        Notification.organization_id == current_user.organization_id
    )
    if unread_only:
        query = query.where(Notification.is_read.is_(False))
    rows = db.execute(query.order_by(Notification.created_at.desc()).limit(limit)).scalars().all()
    return [NotificationOut.model_validate(n) for n in rows]


@router.get("/unread-count")
def unread_count(
    current_user: CurrentUser = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    cnt = db.execute(
        select(func.count(Notification.id)).where(
            Notification.organization_id == current_user.organization_id,
            Notification.is_read.is_(False),
        )
    ).scalar_one()
    return {"unread": cnt}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str,
    current_user: CurrentUser = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    notif = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.organization_id == current_user.organization_id,
        )
    ).scalar_one_or_none()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(notif)
    return NotificationOut.model_validate(notif)


@router.post("/mark-all-read", response_model=MessageResponse)
def mark_all_read(
    current_user: CurrentUser = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    unread = db.execute(
        select(Notification).where(
            Notification.organization_id == current_user.organization_id,
            Notification.is_read.is_(False),
        )
    ).scalars().all()
    for n in unread:
        n.is_read = True
        n.read_at = now
    db.commit()
    return MessageResponse(message=f"Marked {len(unread)} notifications as read.")


@router.post("/scan-reminders")
def scan_reminders(
    current_user: CurrentUser = Depends(require_permission("notifications:read")),
    db: Session = Depends(get_db),
):
    """Check upcoming warranty & software license expirations."""
    today = date.today()
    horizon = today + timedelta(days=30)
    org_id = current_user.organization_id

    exp_assets = db.execute(
        select(Asset).where(
            Asset.organization_id == org_id,
            Asset.is_deleted.is_(False),
            Asset.warranty_expiry.is_not(None),
            Asset.warranty_expiry >= today,
            Asset.warranty_expiry <= horizon,
        )
    ).scalars().all()

    exp_licenses = db.execute(
        select(SoftwareLicense).where(
            SoftwareLicense.organization_id == org_id,
            SoftwareLicense.is_deleted.is_(False),
            SoftwareLicense.expiry_date.is_not(None),
            SoftwareLicense.expiry_date >= today,
            SoftwareLicense.expiry_date <= horizon,
        )
    ).scalars().all()

    return {
        "warranty_expiring_count": len(exp_assets),
        "warranty_expiring": [
            {"asset_tag": a.asset_tag, "name": a.name, "warranty_expiry": str(a.warranty_expiry)}
            for a in exp_assets
        ],
        "license_expiring_count": len(exp_licenses),
        "license_expiring": [
            {
                "product": l.product.name if l.product else "Unknown",
                "expiry_date": str(l.expiry_date),
                "seats": l.seats,
            }
            for l in exp_licenses
        ],
    }
