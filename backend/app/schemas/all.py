"""Pydantic v2 request and response schemas for all OPSPILOT modules."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

TicketStatus = Literal["OPEN", "ASSIGNED", "IN_PROGRESS", "ON_HOLD", "RESOLVED", "CLOSED"]
TicketPriority = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
AssetStatus = Literal["AVAILABLE", "ASSIGNED", "IN_MAINTENANCE", "RETIRED", "LOST"]
EmployeeStatus = Literal["ACTIVE", "ON_LEAVE", "INACTIVE", "TERMINATED"]
TechAvailability = Literal["AVAILABLE", "BUSY", "AWAY", "OFFLINE"]


# --- Auth ---
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    organization_id: str
    organization_name: str
    email: str
    full_name: str
    job_title: Optional[str] = None
    phone: Optional[str] = None
    theme_preference: str = "dark"
    is_active: bool
    must_change_password: bool
    roles: List[str]
    permissions: List[str]
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserProfileResponse


# --- Departments ---
class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=32)
    description: Optional[str] = None
    head_name: Optional[str] = None
    cost_center: Optional[str] = None


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    code: Optional[str] = Field(default=None, min_length=2, max_length=32)
    description: Optional[str] = None
    head_name: Optional[str] = None
    cost_center: Optional[str] = None
    is_active: Optional[bool] = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    code: str
    description: Optional[str] = None
    head_name: Optional[str] = None
    cost_center: Optional[str] = None
    is_active: bool
    employee_count: int = 0
    created_at: datetime
    updated_at: datetime


# --- Employees ---
class EmployeeCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=40)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = None
    job_title: str = Field(min_length=2, max_length=120)
    department_id: Optional[str] = None
    location: Optional[str] = None
    manager_name: Optional[str] = None
    hire_date: Optional[date] = None
    status: EmployeeStatus = "ACTIVE"
    notes: Optional[str] = None


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    job_title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department_id: Optional[str] = None
    location: Optional[str] = None
    manager_name: Optional[str] = None
    hire_date: Optional[date] = None
    status: Optional[EmployeeStatus] = None
    notes: Optional[str] = None
    expected_version: Optional[int] = None


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    employee_code: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: Optional[str] = None
    job_title: str
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    location: Optional[str] = None
    manager_name: Optional[str] = None
    hire_date: Optional[date] = None
    status: str
    notes: Optional[str] = None
    version: int
    assigned_assets_count: int = 0
    open_tickets_count: int = 0
    created_at: datetime
    updated_at: datetime


# --- Technicians ---
class TechnicianCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: Optional[str] = None
    specialization: str = Field(default="General IT", max_length=120)
    skills: List[str] = Field(default_factory=list)
    tier: Literal["L1", "L2", "L3", "LEAD"] = "L2"
    availability_status: TechAvailability = "AVAILABLE"
    max_concurrent_tickets: int = Field(default=10, ge=1, le=100)


class TechnicianUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    phone: Optional[str] = None
    specialization: Optional[str] = None
    skills: Optional[List[str]] = None
    tier: Optional[Literal["L1", "L2", "L3", "LEAD"]] = None
    availability_status: Optional[TechAvailability] = None
    max_concurrent_tickets: Optional[int] = Field(default=None, ge=1, le=100)
    is_active: Optional[bool] = None


class TechnicianOut(BaseModel):
    id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    specialization: str
    skills: List[str]
    tier: str
    availability_status: str
    max_concurrent_tickets: int
    active_tickets: int = 0
    resolved_count: int = 0
    avg_resolution_hours: float = 0.0
    utilization_percent: float = 0.0
    is_active: bool
    created_at: datetime
    updated_at: datetime


# --- Assets ---
class AssetCreate(BaseModel):
    asset_tag: str = Field(min_length=2, max_length=64)
    serial_number: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=160)
    hostname: Optional[str] = None
    category: str = Field(min_length=2, max_length=64)
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    status: AssetStatus = "AVAILABLE"
    lifecycle_stage: Literal["PROCURED", "ACTIVE", "DEPRECATING", "DISPOSED"] = "ACTIVE"
    condition: Literal["NEW", "GOOD", "FAIR", "POOR", "DAMAGED"] = "GOOD"
    department_id: Optional[str] = None
    assigned_employee_id: Optional[str] = None
    location: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    operating_system: Optional[str] = None
    cpu: Optional[str] = None
    ram_gb: Optional[int] = Field(default=None, ge=0, le=8192)
    storage_gb: Optional[int] = Field(default=None, ge=0, le=1048576)
    vendor: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[float] = Field(default=None, ge=0)
    warranty_expiry: Optional[date] = None
    notes: Optional[str] = None


class AssetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    hostname: Optional[str] = None
    category: Optional[str] = None
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    status: Optional[AssetStatus] = None
    lifecycle_stage: Optional[Literal["PROCURED", "ACTIVE", "DEPRECATING", "DISPOSED"]] = None
    condition: Optional[Literal["NEW", "GOOD", "FAIR", "POOR", "DAMAGED"]] = None
    department_id: Optional[str] = None
    location: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    operating_system: Optional[str] = None
    cpu: Optional[str] = None
    ram_gb: Optional[int] = Field(default=None, ge=0, le=8192)
    storage_gb: Optional[int] = Field(default=None, ge=0, le=1048576)
    vendor: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[float] = Field(default=None, ge=0)
    warranty_expiry: Optional[date] = None
    notes: Optional[str] = None
    expected_version: Optional[int] = None


class AssetAssignRequest(BaseModel):
    employee_id: Optional[str] = None
    condition: Optional[str] = None
    notes: Optional[str] = None


class MaintenanceCreate(BaseModel):
    maintenance_type: Literal["PREVENTIVE", "REPAIR", "UPGRADE", "INSPECTION"] = "PREVENTIVE"
    title: str = Field(min_length=2, max_length=200)
    description: Optional[str] = None
    technician_id: Optional[str] = None
    status: Literal["SCHEDULED", "IN_PROGRESS", "COMPLETED", "CANCELLED"] = "SCHEDULED"
    scheduled_date: Optional[date] = None
    completed_date: Optional[date] = None
    cost: Optional[float] = Field(default=None, ge=0)
    vendor: Optional[str] = None
    notes: Optional[str] = None


class MaintenanceOut(BaseModel):
    id: str
    asset_id: str
    technician_id: Optional[str] = None
    technician_name: Optional[str] = None
    maintenance_type: str
    title: str
    description: Optional[str] = None
    status: str
    scheduled_date: Optional[date] = None
    completed_date: Optional[date] = None
    cost: Optional[float] = None
    vendor: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class AssetOut(BaseModel):
    id: str
    asset_tag: str
    serial_number: str
    name: str
    hostname: Optional[str] = None
    category: str
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    status: str
    lifecycle_stage: str
    condition: str
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    assigned_employee_id: Optional[str] = None
    assigned_employee_name: Optional[str] = None
    location: Optional[str] = None
    ip_address: Optional[str] = None
    mac_address: Optional[str] = None
    operating_system: Optional[str] = None
    cpu: Optional[str] = None
    ram_gb: Optional[int] = None
    storage_gb: Optional[int] = None
    vendor: Optional[str] = None
    purchase_date: Optional[date] = None
    purchase_cost: Optional[float] = None
    warranty_expiry: Optional[date] = None
    notes: Optional[str] = None
    version: int
    created_at: datetime
    updated_at: datetime


# --- Software ---
class SoftwareProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    publisher: str = Field(min_length=1, max_length=120)
    version_label: str = Field(min_length=1, max_length=64)
    category: str = Field(default="Productivity", max_length=64)
    platform: str = Field(default="Windows", max_length=64)
    description: Optional[str] = None
    is_approved: bool = True
    total_seats: int = Field(default=0, ge=0)


class SoftwareProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    publisher: Optional[str] = None
    version_label: Optional[str] = None
    category: Optional[str] = None
    platform: Optional[str] = None
    description: Optional[str] = None
    is_approved: Optional[bool] = None
    total_seats: Optional[int] = Field(default=None, ge=0)


class SoftwareLicenseCreate(BaseModel):
    software_product_id: str
    assigned_asset_id: Optional[str] = None
    assigned_employee_id: Optional[str] = None
    license_type: Literal["SUBSCRIPTION", "PERPETUAL", "VOLUME", "OPEN_SOURCE", "TRIAL"] = "SUBSCRIPTION"
    license_key: str = Field(min_length=4, max_length=120)
    seats: int = Field(default=1, ge=1)
    cost: Optional[float] = Field(default=None, ge=0)
    vendor: Optional[str] = None
    purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    notes: Optional[str] = None


class SoftwareProductOut(BaseModel):
    id: str
    name: str
    publisher: str
    version_label: str
    category: str
    platform: str
    description: Optional[str] = None
    is_approved: bool
    total_seats: int
    assigned_seats: int
    license_count: int = 0
    expiring_soon_count: int = 0
    created_at: datetime
    updated_at: datetime


class SoftwareLicenseOut(BaseModel):
    id: str
    software_product_id: str
    product_name: str
    assigned_asset_id: Optional[str] = None
    asset_name: Optional[str] = None
    assigned_employee_id: Optional[str] = None
    employee_name: Optional[str] = None
    license_type: str
    license_key_masked: str
    seats: int
    cost: Optional[float] = None
    vendor: Optional[str] = None
    purchase_date: Optional[date] = None
    expiry_date: Optional[date] = None
    status: str
    notes: Optional[str] = None
    created_at: datetime


# --- Tickets ---
class TicketCreate(BaseModel):
    title: str = Field(min_length=3, max_length=220)
    description: str = Field(min_length=5)
    category: str = Field(default="General", max_length=64)
    priority: TicketPriority = "MEDIUM"
    requester_employee_id: Optional[str] = None
    assigned_technician_id: Optional[str] = None
    asset_id: Optional[str] = None
    source: str = "DESKTOP"


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=220)
    description: Optional[str] = None
    category: Optional[str] = None
    priority: Optional[TicketPriority] = None
    status: Optional[TicketStatus] = None
    resolution_notes: Optional[str] = None
    asset_id: Optional[str] = None
    expected_version: Optional[int] = None


class TicketAssignRequest(BaseModel):
    technician_id: str
    notes: Optional[str] = None


class TicketCommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    is_internal: bool = False


class TicketCommentOut(BaseModel):
    id: str
    ticket_id: str
    author_name: str
    body: str
    is_internal: bool
    created_at: datetime


class TicketHistoryOut(BaseModel):
    id: str
    from_status: Optional[str] = None
    to_status: str
    changed_by_name: str
    note: Optional[str] = None
    created_at: datetime


class TicketAttachmentOut(BaseModel):
    id: str
    original_filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


class TicketOut(BaseModel):
    id: str
    ticket_number: str
    title: str
    description: str
    category: str
    priority: str
    status: str
    source: str
    requester_employee_id: Optional[str] = None
    requester_name: Optional[str] = None
    assigned_technician_id: Optional[str] = None
    assigned_technician_name: Optional[str] = None
    asset_id: Optional[str] = None
    asset_tag: Optional[str] = None
    sla_due_at: Optional[datetime] = None
    first_response_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    sla_breached: bool
    resolution_notes: Optional[str] = None
    version: int
    created_at: datetime
    updated_at: datetime


class TicketDetailOut(TicketOut):
    comments: List[TicketCommentOut] = Field(default_factory=list)
    history: List[TicketHistoryOut] = Field(default_factory=list)
    attachments: List[TicketAttachmentOut] = Field(default_factory=list)


# --- Monitoring ---
class HeartbeatIn(BaseModel):
    hostname: str = Field(min_length=1, max_length=160)
    operating_system: str = Field(min_length=1, max_length=160)
    os_version: Optional[str] = None
    agent_version: str = "1.0.0"
    cpu_percent: float = Field(ge=0.0, le=100.0)
    ram_percent: float = Field(ge=0.0, le=100.0)
    ram_used_gb: Optional[float] = Field(default=None, ge=0.0)
    ram_total_gb: Optional[float] = Field(default=None, ge=0.0)
    disk_percent: float = Field(ge=0.0, le=100.0)
    disk_used_gb: Optional[float] = Field(default=None, ge=0.0)
    disk_total_gb: Optional[float] = Field(default=None, ge=0.0)
    uptime_seconds: Optional[int] = Field(default=None, ge=0)
    authorized: bool = True
    asset_id: Optional[str] = None


class DeviceHealthOut(BaseModel):
    hostname: str
    asset_id: Optional[str] = None
    asset_tag: Optional[str] = None
    operating_system: str
    os_version: Optional[str] = None
    agent_version: str
    cpu_percent: float
    ram_percent: float
    ram_used_gb: Optional[float] = None
    ram_total_gb: Optional[float] = None
    disk_percent: float
    disk_used_gb: Optional[float] = None
    disk_total_gb: Optional[float] = None
    uptime_seconds: Optional[int] = None
    status: str
    last_heartbeat: datetime
    history: List[Dict[str, Any]] = Field(default_factory=list)


# --- Notifications ---
class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    message: str
    category: str
    severity: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime


# --- Audit Logs ---
class AuditLogOut(BaseModel):
    id: str
    actor_email: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    outcome: str
    ip_address: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    created_at: datetime


# --- Settings ---
class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    domain: Optional[str] = None
    industry: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    timezone: Optional[str] = None


class UserPreferencesUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    job_title: Optional[str] = None
    phone: Optional[str] = None
    theme_preference: Optional[Literal["dark", "light", "system"]] = None
    notification_preferences: Optional[Dict[str, bool]] = None


class UserCreateRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    job_title: Optional[str] = None
    role_names: List[str] = Field(default_factory=lambda: ["EMPLOYEE"])


class UserRoleUpdateRequest(BaseModel):
    role_names: List[str] = Field(min_length=1)
    is_active: Optional[bool] = None
