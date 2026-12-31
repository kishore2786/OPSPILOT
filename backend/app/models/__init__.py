"""Export all ORM models for Alembic metadata discovery."""
from app.models.assets import (
    Asset,
    AssetAssignment,
    AssetMaintenance,
    SoftwareLicense,
    SoftwareProduct,
)
from app.models.directory import Department, Employee, Technician
from app.models.identity import (
    Organization,
    PasswordResetToken,
    Permission,
    RefreshToken,
    Role,
    RolePermission,
    User,
    UserRole,
)
from app.models.operations import (
    AuditLog,
    DeviceHeartbeat,
    Notification,
    SyncIdempotencyKey,
)
from app.models.tickets import (
    SLAPolicy,
    Ticket,
    TicketAssignment,
    TicketAttachment,
    TicketComment,
    TicketStatusHistory,
)

__all__ = [
    "Organization",
    "Role",
    "Permission",
    "RolePermission",
    "User",
    "UserRole",
    "RefreshToken",
    "PasswordResetToken",
    "Department",
    "Employee",
    "Technician",
    "Asset",
    "AssetAssignment",
    "AssetMaintenance",
    "SoftwareProduct",
    "SoftwareLicense",
    "SLAPolicy",
    "Ticket",
    "TicketComment",
    "TicketAttachment",
    "TicketAssignment",
    "TicketStatusHistory",
    "Notification",
    "AuditLog",
    "DeviceHeartbeat",
    "SyncIdempotencyKey",
]
