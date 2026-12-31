"""Dashboard analytics endpoint powered by live database aggregations."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_permission
from app.core.database import get_db
from app.models.assets import Asset, SoftwareLicense
from app.models.directory import Employee, Technician
from app.models.operations import AuditLog, DeviceHeartbeat
from app.models.tickets import Ticket

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    current_user: CurrentUser = Depends(require_permission("dashboard:read")),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    now = datetime.now(timezone.utc)
    today = date.today()

    total_employees = db.execute(
        select(func.count(Employee.id)).where(
            Employee.organization_id == org_id, Employee.is_deleted.is_(False)
        )
    ).scalar_one()

    total_assets = db.execute(
        select(func.count(Asset.id)).where(
            Asset.organization_id == org_id, Asset.is_deleted.is_(False)
        )
    ).scalar_one()

    open_tickets = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.organization_id == org_id,
            Ticket.is_deleted.is_(False),
            Ticket.status == "OPEN",
        )
    ).scalar_one()

    pending_tickets = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.organization_id == org_id,
            Ticket.is_deleted.is_(False),
            Ticket.status.in_(["ASSIGNED", "IN_PROGRESS", "ON_HOLD"]),
        )
    ).scalar_one()

    resolved_tickets = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.organization_id == org_id,
            Ticket.is_deleted.is_(False),
            Ticket.status.in_(["RESOLVED", "CLOSED"]),
        )
    ).scalar_one()

    total_tickets = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.organization_id == org_id, Ticket.is_deleted.is_(False)
        )
    ).scalar_one()

    sla_breached_count = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.organization_id == org_id,
            Ticket.is_deleted.is_(False),
            Ticket.status.notin_(["RESOLVED", "CLOSED"]),
            Ticket.sla_due_at < now,
        )
    ).scalar_one()

    warranties_expiring = db.execute(
        select(func.count(Asset.id)).where(
            Asset.organization_id == org_id,
            Asset.is_deleted.is_(False),
            Asset.warranty_expiry.is_not(None),
            Asset.warranty_expiry >= today,
            Asset.warranty_expiry <= today + timedelta(days=30),
        )
    ).scalar_one()

    licenses_expiring = db.execute(
        select(func.count(SoftwareLicense.id)).where(
            SoftwareLicense.organization_id == org_id,
            SoftwareLicense.is_deleted.is_(False),
            SoftwareLicense.expiry_date.is_not(None),
            SoftwareLicense.expiry_date >= today,
            SoftwareLicense.expiry_date <= today + timedelta(days=30),
        )
    ).scalar_one()

    # Asset status distribution
    asset_rows = db.execute(
        select(Asset.status, func.count(Asset.id))
        .where(Asset.organization_id == org_id, Asset.is_deleted.is_(False))
        .group_by(Asset.status)
    ).all()
    asset_status_chart = [{"status": row[0], "count": row[1]} for row in asset_rows]

    # Ticket priority distribution
    prio_rows = db.execute(
        select(Ticket.priority, func.count(Ticket.id))
        .where(Ticket.organization_id == org_id, Ticket.is_deleted.is_(False))
        .group_by(Ticket.priority)
    ).all()
    ticket_priority_chart = [{"priority": row[0], "count": row[1]} for row in prio_rows]

    # Ticket trend over last 7 days
    all_tickets = db.execute(
        select(Ticket.created_at, Ticket.resolved_at).where(
            Ticket.organization_id == org_id, Ticket.is_deleted.is_(False)
        )
    ).all()
    trend_buckets = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        created_c = sum(1 for c, _ in all_tickets if c and c.date() == day)
        resolved_c = sum(1 for _, r in all_tickets if r and r.date() == day)
        trend_buckets.append(
            {"date": day.strftime("%b %d"), "created": created_c, "resolved": resolved_c}
        )

    # Technician workload
    techs = db.execute(
        select(Technician).where(
            Technician.organization_id == org_id, Technician.is_deleted.is_(False)
        )
    ).scalars().all()
    workload = []
    for tech in techs:
        active_cnt = db.execute(
            select(func.count(Ticket.id)).where(
                Ticket.organization_id == org_id,
                Ticket.is_deleted.is_(False),
                Ticket.assigned_technician_id == tech.id,
                Ticket.status.notin_(["RESOLVED", "CLOSED"]),
            )
        ).scalar_one()
        workload.append(
            {
                "id": tech.id,
                "name": tech.full_name,
                "tier": tech.tier,
                "availability": tech.availability_status,
                "active_tickets": active_cnt,
                "max_tickets": tech.max_concurrent_tickets,
                "resolved_count": tech.resolved_count,
            }
        )

    # Monitored device summary
    hosts = db.execute(
        select(DeviceHeartbeat.hostname)
        .where(DeviceHeartbeat.organization_id == org_id)
        .distinct()
    ).scalars().all()
    healthy_hosts = 0
    for h in hosts:
        latest = db.execute(
            select(DeviceHeartbeat)
            .where(DeviceHeartbeat.organization_id == org_id, DeviceHeartbeat.hostname == h)
            .order_by(DeviceHeartbeat.recorded_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if latest and latest.disk_percent < 85 and latest.cpu_percent < 85 and latest.ram_percent < 85:
            healthy_hosts += 1

    # Recent activity
    recent_logs = db.execute(
        select(AuditLog)
        .where(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(8)
    ).scalars().all()
    recent_activity = [
        {
            "id": log.id,
            "action": log.action,
            "actor": log.actor_email or "System",
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "outcome": log.outcome,
            "created_at": log.created_at.isoformat(),
        }
        for log in recent_logs
    ]

    return {
        "kpis": {
            "total_employees": total_employees,
            "total_assets": total_assets,
            "total_tickets": total_tickets,
            "open_tickets": open_tickets,
            "pending_tickets": pending_tickets,
            "resolved_tickets": resolved_tickets,
            "sla_breached": sla_breached_count,
            "warranties_expiring_30d": warranties_expiring,
            "licenses_expiring_30d": licenses_expiring,
            "monitored_devices": len(hosts),
            "healthy_devices": healthy_hosts,
        },
        "ticket_trend": trend_buckets,
        "asset_status_chart": asset_status_chart,
        "ticket_priority_chart": ticket_priority_chart,
        "technician_workload": workload,
        "recent_activity": recent_activity,
    }
