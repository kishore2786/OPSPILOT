"""Software Inventory & License Tracking API."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, require_permission
from app.core.database import get_db
from app.models.assets import SoftwareLicense, SoftwareProduct
from app.schemas.all import (
    SoftwareLicenseCreate,
    SoftwareLicenseOut,
    SoftwareProductCreate,
    SoftwareProductOut,
    SoftwareProductUpdate,
)
from app.services.audit import record_audit_event

router = APIRouter(prefix="/software", tags=["Software Inventory"])


def _mask_key(raw: str) -> str:
    clean = raw.strip()
    if len(clean) <= 6:
        return "*" * len(clean)
    return f"{clean[:3]}-****-****-{clean[-4:]}"


def _prod_to_out(db: Session, p: SoftwareProduct) -> SoftwareProductOut:
    today = date.today()
    lic_count = db.execute(
        select(func.count(SoftwareLicense.id)).where(
            SoftwareLicense.software_product_id == p.id,
            SoftwareLicense.is_deleted.is_(False),
        )
    ).scalar_one()
    exp_soon = db.execute(
        select(func.count(SoftwareLicense.id)).where(
            SoftwareLicense.software_product_id == p.id,
            SoftwareLicense.is_deleted.is_(False),
            SoftwareLicense.expiry_date.is_not(None),
            SoftwareLicense.expiry_date <= today + timedelta(days=30),
        )
    ).scalar_one()
    return SoftwareProductOut(
        id=p.id,
        name=p.name,
        publisher=p.publisher,
        version_label=p.version_label,
        category=p.category,
        platform=p.platform,
        description=p.description,
        is_approved=p.is_approved,
        total_seats=p.total_seats,
        assigned_seats=p.assigned_seats,
        license_count=lic_count,
        expiring_soon_count=exp_soon,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


@router.get("/products", response_model=list[SoftwareProductOut])
def list_products(
    search: Optional[str] = Query(default=None),
    current_user: CurrentUser = Depends(require_permission("software:read")),
    db: Session = Depends(get_db),
):
    query = select(SoftwareProduct).where(
        SoftwareProduct.organization_id == current_user.organization_id,
        SoftwareProduct.is_deleted.is_(False),
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.where(
            SoftwareProduct.name.ilike(like) | SoftwareProduct.publisher.ilike(like)
        )
    rows = db.execute(query.order_by(SoftwareProduct.name.asc())).scalars().all()
    return [_prod_to_out(db, p) for p in rows]


@router.post("/products", response_model=SoftwareProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: SoftwareProductCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("software:write")),
    db: Session = Depends(get_db),
):
    prod = SoftwareProduct(
        organization_id=current_user.organization_id,
        **payload.model_dump(),
    )
    db.add(prod)
    db.flush()
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="SOFTWARE_CREATED",
        resource_type="software",
        resource_id=prod.id,
        ip_address=get_client_ip(request),
        details={"name": prod.name, "version": prod.version_label},
    )
    db.commit()
    db.refresh(prod)
    return _prod_to_out(db, prod)


@router.patch("/products/{product_id}", response_model=SoftwareProductOut)
def update_product(
    product_id: str,
    payload: SoftwareProductUpdate,
    current_user: CurrentUser = Depends(require_permission("software:write")),
    db: Session = Depends(get_db),
):
    prod = db.execute(
        select(SoftwareProduct).where(
            SoftwareProduct.id == product_id,
            SoftwareProduct.organization_id == current_user.organization_id,
            SoftwareProduct.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Software product not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(prod, k, v)
    prod.version += 1
    db.commit()
    db.refresh(prod)
    return _prod_to_out(db, prod)


@router.get("/licenses", response_model=list[SoftwareLicenseOut])
def list_licenses(
    expiring_only: bool = Query(default=False),
    current_user: CurrentUser = Depends(require_permission("software:read")),
    db: Session = Depends(get_db),
):
    query = select(SoftwareLicense).where(
        SoftwareLicense.organization_id == current_user.organization_id,
        SoftwareLicense.is_deleted.is_(False),
    )
    if expiring_only:
        query = query.where(
            SoftwareLicense.expiry_date.is_not(None),
            SoftwareLicense.expiry_date <= date.today() + timedelta(days=30),
        )
    rows = db.execute(query.order_by(SoftwareLicense.expiry_date.asc())).scalars().all()
    return [
        SoftwareLicenseOut(
            id=lic.id,
            software_product_id=lic.software_product_id,
            product_name=lic.product.name if lic.product else "Unknown",
            assigned_asset_id=lic.assigned_asset_id,
            asset_name=f"{lic.asset.asset_tag} ({lic.asset.name})" if lic.asset else None,
            assigned_employee_id=lic.assigned_employee_id,
            employee_name=lic.employee.full_name if lic.employee else None,
            license_type=lic.license_type,
            license_key_masked=lic.license_key_masked,
            seats=lic.seats,
            cost=lic.cost,
            vendor=lic.vendor,
            purchase_date=lic.purchase_date,
            expiry_date=lic.expiry_date,
            status=lic.status,
            notes=lic.notes,
            created_at=lic.created_at,
        )
        for lic in rows
    ]


@router.post("/licenses", response_model=SoftwareLicenseOut, status_code=status.HTTP_201_CREATED)
def create_license(
    payload: SoftwareLicenseCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("software:write")),
    db: Session = Depends(get_db),
):
    prod = db.execute(
        select(SoftwareProduct).where(
            SoftwareProduct.id == payload.software_product_id,
            SoftwareProduct.organization_id == current_user.organization_id,
            SoftwareProduct.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not prod:
        raise HTTPException(status_code=404, detail="Software product not found.")

    lic = SoftwareLicense(
        organization_id=current_user.organization_id,
        software_product_id=payload.software_product_id,
        assigned_asset_id=payload.assigned_asset_id,
        assigned_employee_id=payload.assigned_employee_id,
        license_type=payload.license_type,
        license_key_masked=_mask_key(payload.license_key),
        seats=payload.seats,
        cost=payload.cost,
        vendor=payload.vendor,
        purchase_date=payload.purchase_date,
        expiry_date=payload.expiry_date,
        notes=payload.notes,
    )
    db.add(lic)
    prod.assigned_seats += 1 if payload.assigned_asset_id or payload.assigned_employee_id else 0
    if payload.seats > 0 and prod.total_seats < payload.seats:
        prod.total_seats = payload.seats
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="LICENSE_CREATED",
        resource_type="software_license",
        resource_id=prod.name,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(lic)
    return SoftwareLicenseOut(
        id=lic.id,
        software_product_id=lic.software_product_id,
        product_name=prod.name,
        assigned_asset_id=lic.assigned_asset_id,
        asset_name=f"{lic.asset.asset_tag} ({lic.asset.name})" if lic.asset else None,
        assigned_employee_id=lic.assigned_employee_id,
        employee_name=lic.employee.full_name if lic.employee else None,
        license_type=lic.license_type,
        license_key_masked=lic.license_key_masked,
        seats=lic.seats,
        cost=lic.cost,
        vendor=lic.vendor,
        purchase_date=lic.purchase_date,
        expiry_date=lic.expiry_date,
        status=lic.status,
        notes=lic.notes,
        created_at=lic.created_at,
    )
