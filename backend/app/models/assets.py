"""Hardware assets, assignments, maintenance, and software inventory models."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, VersionMixin


class Asset(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, VersionMixin):
    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("organization_id", "asset_tag", name="uq_assets_org_tag"),
        UniqueConstraint("organization_id", "serial_number", name="uq_assets_org_serial"),
        Index("ix_assets_org_status", "organization_id", "status"),
        Index("ix_assets_org_category", "organization_id", "category"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    department_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_employee_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True
    )
    asset_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    hostname: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="AVAILABLE", nullable=False)
    lifecycle_stage: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    condition: Mapped[str] = mapped_column(String(32), default="GOOD", nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    mac_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    operating_system: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    cpu: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    ram_gb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    storage_gb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    vendor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    purchase_cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    warranty_expiry: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    assigned_employee = relationship("Employee", foreign_keys=[assigned_employee_id])
    department = relationship("Department", foreign_keys=[department_id])


class AssetAssignment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "asset_assignments"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    returned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    condition_on_assign: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    condition_on_return: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AssetMaintenance(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "asset_maintenance"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    technician_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("technicians.id", ondelete="SET NULL"), nullable=True
    )
    maintenance_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="SCHEDULED", nullable=False)
    scheduled_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    completed_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vendor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SoftwareProduct(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, VersionMixin):
    __tablename__ = "software_products"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", "version_label", name="uq_software_org_name_ver"),
    )

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    publisher: Mapped[str] = mapped_column(String(120), nullable=False)
    version_label: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="Productivity", nullable=False)
    platform: Mapped[str] = mapped_column(String(64), default="Windows", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_approved: Mapped[bool] = mapped_column(default=True, nullable=False)
    total_seats: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    assigned_seats: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class SoftwareLicense(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "software_licenses"

    organization_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    software_product_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("software_products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_asset_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("assets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_employee_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, index=True
    )
    license_type: Mapped[str] = mapped_column(String(40), default="SUBSCRIPTION", nullable=False)
    license_key_masked: Mapped[str] = mapped_column(String(120), nullable=False)
    seats: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    cost: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vendor: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    purchase_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    product = relationship("SoftwareProduct", foreign_keys=[software_product_id])
    asset = relationship("Asset", foreign_keys=[assigned_asset_id])
    employee = relationship("Employee", foreign_keys=[assigned_employee_id])
