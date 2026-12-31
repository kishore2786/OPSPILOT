"""Hardware Asset Management, assignments, and maintenance API."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, require_permission
from app.core.database import get_db
from app.models.assets import Asset, AssetAssignment, AssetMaintenance
from app.models.directory import Employee, Technician
from app.schemas.all import (
    AssetAssignRequest,
    AssetCreate,
    AssetOut,
    AssetUpdate,
    MaintenanceCreate,
    MaintenanceOut,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.audit import record_audit_event

router = APIRouter(prefix="/assets", tags=["Assets"])


def _asset_to_out(a: Asset) -> AssetOut:
    return AssetOut(
        id=a.id,
        asset_tag=a.asset_tag,
        serial_number=a.serial_number,
        name=a.name,
        hostname=a.hostname,
        category=a.category,
        manufacturer=a.manufacturer,
        model=a.model,
        status=a.status,
        lifecycle_stage=a.lifecycle_stage,
        condition=a.condition,
        department_id=a.department_id,
        department_name=a.department.name if a.department else None,
        assigned_employee_id=a.assigned_employee_id,
        assigned_employee_name=a.assigned_employee.full_name if a.assigned_employee else None,
        location=a.location,
        ip_address=a.ip_address,
        mac_address=a.mac_address,
        operating_system=a.operating_system,
        cpu=a.cpu,
        ram_gb=a.ram_gb,
        storage_gb=a.storage_gb,
        vendor=a.vendor,
        purchase_date=a.purchase_date,
        purchase_cost=a.purchase_cost,
        warranty_expiry=a.warranty_expiry,
        notes=a.notes,
        version=a.version,
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


@router.get("", response_model=PaginatedResponse[AssetOut])
def list_assets(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: CurrentUser = Depends(require_permission("assets:read")),
    db: Session = Depends(get_db),
):
    query = select(Asset).where(
        Asset.organization_id == current_user.organization_id,
        Asset.is_deleted.is_(False),
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.where(
            or_(
                Asset.asset_tag.ilike(like),
                Asset.serial_number.ilike(like),
                Asset.name.ilike(like),
                Asset.hostname.ilike(like),
                Asset.manufacturer.ilike(like),
                Asset.model.ilike(like),
            )
        )
    if status_filter:
        query = query.where(Asset.status == status_filter)
    if category:
        query = query.where(Asset.category == category)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = db.execute(
        query.order_by(Asset.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).scalars().all()

    return PaginatedResponse(
        items=[_asset_to_out(a) for a in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{asset_id}")
def get_asset_detail(
    asset_id: str,
    current_user: CurrentUser = Depends(require_permission("assets:read")),
    db: Session = Depends(get_db),
):
    asset = db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.organization_id == current_user.organization_id,
            Asset.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    maintenance = db.execute(
        select(AssetMaintenance)
        .where(AssetMaintenance.asset_id == asset.id)
        .order_by(AssetMaintenance.created_at.desc())
    ).scalars().all()
    m_out = []
    for m in maintenance:
        tech = db.get(Technician, m.technician_id) if m.technician_id else None
        m_out.append(
            MaintenanceOut(
                id=m.id,
                asset_id=m.asset_id,
                technician_id=m.technician_id,
                technician_name=tech.full_name if tech else None,
                maintenance_type=m.maintenance_type,
                title=m.title,
                description=m.description,
                status=m.status,
                scheduled_date=m.scheduled_date,
                completed_date=m.completed_date,
                cost=m.cost,
                vendor=m.vendor,
                notes=m.notes,
                created_at=m.created_at,
            )
        )

    assignments = db.execute(
        select(AssetAssignment)
        .where(AssetAssignment.asset_id == asset.id)
        .order_by(AssetAssignment.assigned_at.desc())
    ).scalars().all()
    a_hist = []
    for asn in assignments:
        emp = db.get(Employee, asn.employee_id)
        a_hist.append(
            {
                "id": asn.id,
                "employee_name": emp.full_name if emp else "Unknown",
                "assigned_at": asn.assigned_at.isoformat(),
                "returned_at": asn.returned_at.isoformat() if asn.returned_at else None,
                "condition_on_assign": asn.condition_on_assign,
                "notes": asn.notes,
            }
        )

    return {"asset": _asset_to_out(asset), "maintenance": m_out, "assignments": a_hist}


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    dup = db.execute(
        select(Asset).where(
            Asset.organization_id == current_user.organization_id,
            or_(
                Asset.asset_tag == payload.asset_tag.strip(),
                Asset.serial_number == payload.serial_number.strip(),
            ),
            Asset.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(
            status_code=409,
            detail="Asset with that tag or serial number already exists.",
        )

    status_val = "ASSIGNED" if payload.assigned_employee_id and payload.status == "AVAILABLE" else payload.status
    asset = Asset(
        organization_id=current_user.organization_id,
        **{**payload.model_dump(), "asset_tag": payload.asset_tag.strip(), "serial_number": payload.serial_number.strip(), "status": status_val},
    )
    db.add(asset)
    db.flush()

    if payload.assigned_employee_id:
        db.add(
            AssetAssignment(
                organization_id=current_user.organization_id,
                asset_id=asset.id,
                employee_id=payload.assigned_employee_id,
                assigned_by_user_id=current_user.id,
                assigned_at=datetime.now(timezone.utc),
                condition_on_assign=asset.condition,
            )
        )

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="ASSET_CREATED",
        resource_type="asset",
        resource_id=asset.asset_tag,
        ip_address=get_client_ip(request),
        details={"serial_number": asset.serial_number, "category": asset.category},
    )
    db.commit()
    db.refresh(asset)
    return _asset_to_out(asset)


@router.patch("/{asset_id}", response_model=AssetOut)
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    asset = db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.organization_id == current_user.organization_id,
            Asset.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    if payload.expected_version is not None and asset.version != payload.expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflict detected: server version is {asset.version}.",
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    for k, v in updates.items():
        setattr(asset, k, v)
    asset.version += 1

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="ASSET_UPDATED",
        resource_type="asset",
        resource_id=asset.asset_tag,
        ip_address=get_client_ip(request),
        details={"fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(asset)
    return _asset_to_out(asset)


@router.post("/{asset_id}/assign", response_model=AssetOut)
def assign_or_unassign_asset(
    asset_id: str,
    payload: AssetAssignRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    asset = db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.organization_id == current_user.organization_id,
            Asset.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    now = datetime.now(timezone.utc)
    open_asn = db.execute(
        select(AssetAssignment).where(
            AssetAssignment.asset_id == asset.id,
            AssetAssignment.returned_at.is_(None),
        )
    ).scalars().all()
    for oa in open_asn:
        oa.returned_at = now
        oa.condition_on_return = payload.condition or asset.condition

    if payload.employee_id:
        emp = db.execute(
            select(Employee).where(
                Employee.id == payload.employee_id,
                Employee.organization_id == current_user.organization_id,
                Employee.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        if not emp:
            raise HTTPException(status_code=404, detail="Employee not found.")
        asset.assigned_employee_id = emp.id
        asset.department_id = emp.department_id or asset.department_id
        asset.status = "ASSIGNED"
        db.add(
            AssetAssignment(
                organization_id=current_user.organization_id,
                asset_id=asset.id,
                employee_id=emp.id,
                assigned_by_user_id=current_user.id,
                assigned_at=now,
                condition_on_assign=payload.condition or asset.condition,
                notes=payload.notes,
            )
        )
        action = "ASSET_ASSIGNED"
        details = {"employee": emp.full_name}
    else:
        asset.assigned_employee_id = None
        asset.status = "AVAILABLE"
        action = "ASSET_RETURNED"
        details = {}

    asset.version += 1
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action=action,
        resource_type="asset",
        resource_id=asset.asset_tag,
        ip_address=get_client_ip(request),
        details=details,
    )
    db.commit()
    db.refresh(asset)
    return _asset_to_out(asset)


@router.post("/{asset_id}/maintenance", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def add_maintenance(
    asset_id: str,
    payload: MaintenanceCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    asset = db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.organization_id == current_user.organization_id,
            Asset.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    m = AssetMaintenance(
        organization_id=current_user.organization_id,
        asset_id=asset.id,
        **payload.model_dump(),
    )
    db.add(m)
    if payload.status == "IN_PROGRESS":
        asset.status = "IN_MAINTENANCE"
    elif payload.status == "COMPLETED" and asset.status == "IN_MAINTENANCE":
        asset.status = "ASSIGNED" if asset.assigned_employee_id else "AVAILABLE"

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="ASSET_MAINTENANCE_LOGGED",
        resource_type="asset",
        resource_id=asset.asset_tag,
        ip_address=get_client_ip(request),
        details={"title": payload.title, "status": payload.status},
    )
    db.commit()
    db.refresh(m)
    tech = db.get(Technician, m.technician_id) if m.technician_id else None
    return MaintenanceOut(
        id=m.id,
        asset_id=m.asset_id,
        technician_id=m.technician_id,
        technician_name=tech.full_name if tech else None,
        maintenance_type=m.maintenance_type,
        title=m.title,
        description=m.description,
        status=m.status,
        scheduled_date=m.scheduled_date,
        completed_date=m.completed_date,
        cost=m.cost,
        vendor=m.vendor,
        notes=m.notes,
        created_at=m.created_at,
    )


@router.delete("/{asset_id}", response_model=MessageResponse)
def retire_asset(
    asset_id: str,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("assets:write")),
    db: Session = Depends(get_db),
):
    asset = db.execute(
        select(Asset).where(
            Asset.id == asset_id,
            Asset.organization_id == current_user.organization_id,
            Asset.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found.")

    asset.is_deleted = True
    asset.deleted_at = datetime.now(timezone.utc)
    asset.status = "RETIRED"
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="ASSET_RETIRED",
        resource_type="asset",
        resource_id=asset.asset_tag,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message=f"Asset {asset.asset_tag} retired.")
