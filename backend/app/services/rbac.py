"""RBAC permission definitions and role-permission helpers."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.identity import Permission, Role, RolePermission, UserRole

ALL_PERMISSIONS: list[tuple[str, str, str]] = [
    ("dashboard:read", "dashboard", "View overview metrics and charts"),
    ("employees:read", "employees", "View employees and departments"),
    ("employees:write", "employees", "Create, update, and deactivate employees and departments"),
    ("tickets:read", "tickets", "View support tickets"),
    ("tickets:write", "tickets", "Create, update, comment, and resolve tickets"),
    ("tickets:assign", "tickets", "Assign technicians to tickets"),
    ("tickets:delete", "tickets", "Soft-delete tickets"),
    ("assets:read", "assets", "View hardware assets and maintenance"),
    ("assets:write", "assets", "Create, update, assign, and maintain assets"),
    ("technicians:read", "technicians", "View technician profiles and workload"),
    ("technicians:write", "technicians", "Manage technician profiles and availability"),
    ("software:read", "software", "View software inventory and licenses"),
    ("software:write", "software", "Manage software products and licenses"),
    ("monitoring:read", "monitoring", "View device health monitoring"),
    ("monitoring:write", "monitoring", "Submit or manage authorized monitoring heartbeats"),
    ("notifications:read", "notifications", "View and mark notifications"),
    ("reports:read", "reports", "View and export reports"),
    ("audit:read", "audit", "View security and business audit logs"),
    ("settings:read", "settings", "View organization and system settings"),
    ("settings:write", "settings", "Modify organization settings, roles, and backups"),
    ("users:manage", "users", "Manage user accounts and role assignments"),
]

DEFAULT_ROLE_MAP: dict[str, tuple[str, str, list[str]]] = {
    "ADMIN": (
        "Administrator",
        "Full platform administration and security control.",
        [code for code, _, _ in ALL_PERMISSIONS],
    ),
    "IT_MANAGER": (
        "IT Manager",
        "Manage tickets, technicians, assets, software, monitoring, and reports.",
        [
            "dashboard:read",
            "employees:read",
            "employees:write",
            "tickets:read",
            "tickets:write",
            "tickets:assign",
            "assets:read",
            "assets:write",
            "technicians:read",
            "technicians:write",
            "software:read",
            "software:write",
            "monitoring:read",
            "monitoring:write",
            "notifications:read",
            "reports:read",
            "audit:read",
            "settings:read",
        ],
    ),
    "TECHNICIAN": (
        "IT Technician",
        "Handle assigned tickets, assets, maintenance, and monitoring.",
        [
            "dashboard:read",
            "employees:read",
            "tickets:read",
            "tickets:write",
            "assets:read",
            "assets:write",
            "technicians:read",
            "software:read",
            "monitoring:read",
            "monitoring:write",
            "notifications:read",
            "reports:read",
        ],
    ),
    "EMPLOYEE": (
        "Employee",
        "Submit and track own support requests and view assigned assets.",
        [
            "dashboard:read",
            "tickets:read",
            "tickets:write",
            "assets:read",
            "notifications:read",
        ],
    ),
    "AUDITOR": (
        "Security Auditor",
        "Read-only access to reports, inventory, and audit logs.",
        [
            "dashboard:read",
            "employees:read",
            "tickets:read",
            "assets:read",
            "technicians:read",
            "software:read",
            "monitoring:read",
            "notifications:read",
            "reports:read",
            "audit:read",
            "settings:read",
        ],
    ),
}


def ensure_permissions_and_roles(db: Session, org_id: str) -> dict[str, Role]:
    """Ensure all canonical permissions and default org roles exist."""
    existing_perms = {
        p.code: p for p in db.execute(select(Permission)).scalars().all()
    }
    for code, module, desc in ALL_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, module=module, description=desc)
            db.add(perm)
            db.flush()
            existing_perms[code] = perm

    existing_roles = {
        r.name: r
        for r in db.execute(select(Role).where(Role.organization_id == org_id)).scalars().all()
    }
    for role_name, (display_name, desc, perm_codes) in DEFAULT_ROLE_MAP.items():
        role = existing_roles.get(role_name)
        if role is None:
            role = Role(
                organization_id=org_id,
                name=role_name,
                display_name=display_name,
                description=desc,
                is_system=True,
            )
            db.add(role)
            db.flush()
            existing_roles[role_name] = role

        current_perm_ids = {
            rp.permission_id
            for rp in db.execute(
                select(RolePermission).where(RolePermission.role_id == role.id)
            ).scalars().all()
        }
        for code in perm_codes:
            perm = existing_perms[code]
            if perm.id not in current_perm_ids:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    db.flush()
    return existing_roles


def get_user_roles_and_permissions(db: Session, user_id: str) -> tuple[list[str], list[str]]:
    role_rows = db.execute(
        select(Role)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    ).scalars().all()
    roles = sorted({r.name for r in role_rows})
    if not role_rows:
        return [], []
    role_ids = [r.id for r in role_rows]
    perm_codes = db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id.in_(role_ids))
    ).scalars().all()
    return roles, sorted(set(perm_codes))
