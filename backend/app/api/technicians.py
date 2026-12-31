"""Technician profiles, skills, workload, and performance API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, require_permission
from app.core.database import get_db
from app.models.directory import Technician
from app.models.tickets import Ticket
from app.schemas.all import TechnicianCreate, TechnicianOut, TechnicianUpdate
from app.services.audit import record_audit_event

router = APIRouter(prefix="/technicians", tags=["Technicians"])


def _tech_to_out(db: Session, tech: Technician) -> TechnicianOut:
    active_cnt = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.organization_id == tech.organization_id,
            Ticket.assigned_technician_id == tech.id,
            Ticket.is_deleted.is_(False),
            Ticket.status.notin_(["RESOLVED", "CLOSED"]),
        )
    ).scalar_one()
    skills = [s.strip() for s in (tech.skills_csv or "").split(",") if s.strip()]
    util = round((active_cnt / max(1, tech.max_concurrent_tickets)) * 100, 1)
    return TechnicianOut(
        id=tech.id,
        full_name=tech.full_name,
        email=tech.email,
        phone=tech.phone,
        specialization=tech.specialization,
        skills=skills,
        tier=tech.tier,
        availability_status=tech.availability_status,
        max_concurrent_tickets=tech.max_concurrent_tickets,
        active_tickets=active_cnt,
        resolved_count=tech.resolved_count,
        avg_resolution_hours=round(tech.avg_resolution_hours, 1),
        utilization_percent=min(100.0, util),
        is_active=tech.is_active,
        created_at=tech.created_at,
        updated_at=tech.updated_at,
    )


@router.get("", response_model=list[TechnicianOut])
def list_technicians(
    current_user: CurrentUser = Depends(require_permission("technicians:read")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Technician)
        .where(
            Technician.organization_id == current_user.organization_id,
            Technician.is_deleted.is_(False),
        )
        .order_by(Technician.full_name.asc())
    ).scalars().all()
    return [_tech_to_out(db, t) for t in rows]


@router.post("", response_model=TechnicianOut, status_code=status.HTTP_201_CREATED)
def create_technician(
    payload: TechnicianCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("technicians:write")),
    db: Session = Depends(get_db),
):
    existing = db.execute(
        select(Technician).where(
            Technician.organization_id == current_user.organization_id,
            Technician.email == payload.email.lower().strip(),
            Technician.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Technician with that email already exists.")

    tech = Technician(
        organization_id=current_user.organization_id,
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone,
        specialization=payload.specialization,
        skills_csv=",".join(s.strip() for s in payload.skills if s.strip()),
        tier=payload.tier,
        availability_status=payload.availability_status,
        max_concurrent_tickets=payload.max_concurrent_tickets,
    )
    db.add(tech)
    db.flush()
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="TECHNICIAN_CREATED",
        resource_type="technician",
        resource_id=tech.id,
        ip_address=get_client_ip(request),
        details={"email": tech.email, "tier": tech.tier},
    )
    db.commit()
    db.refresh(tech)
    return _tech_to_out(db, tech)


@router.patch("/{technician_id}", response_model=TechnicianOut)
def update_technician(
    technician_id: str,
    payload: TechnicianUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("technicians:write")),
    db: Session = Depends(get_db),
):
    tech = db.execute(
        select(Technician).where(
            Technician.id == technician_id,
            Technician.organization_id == current_user.organization_id,
            Technician.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not tech:
        raise HTTPException(status_code=404, detail="Technician not found.")

    data = payload.model_dump(exclude_unset=True)
    if "skills" in data:
        tech.skills_csv = ",".join(s.strip() for s in (data.pop("skills") or []) if s.strip())
    for k, v in data.items():
        setattr(tech, k, v)
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="TECHNICIAN_UPDATED",
        resource_type="technician",
        resource_id=tech.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(tech)
    return _tech_to_out(db, tech)
