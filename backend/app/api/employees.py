"""Employees and Departments management API."""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, require_permission
from app.core.database import get_db
from app.models.assets import Asset
from app.models.directory import Department, Employee
from app.models.tickets import Ticket
from app.schemas.all import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.audit import record_audit_event

router = APIRouter(tags=["Employees & Departments"])


def _dept_to_out(db: Session, dept: Department) -> DepartmentOut:
    cnt = db.execute(
        select(func.count(Employee.id)).where(
            Employee.department_id == dept.id, Employee.is_deleted.is_(False)
        )
    ).scalar_one()
    return DepartmentOut(
        id=dept.id,
        name=dept.name,
        code=dept.code,
        description=dept.description,
        head_name=dept.head_name,
        cost_center=dept.cost_center,
        is_active=dept.is_active,
        employee_count=cnt,
        created_at=dept.created_at,
        updated_at=dept.updated_at,
    )


def _emp_to_out(db: Session, emp: Employee) -> EmployeeOut:
    dept_name = emp.department.name if emp.department else None
    asset_cnt = db.execute(
        select(func.count(Asset.id)).where(
            Asset.assigned_employee_id == emp.id, Asset.is_deleted.is_(False)
        )
    ).scalar_one()
    open_t_cnt = db.execute(
        select(func.count(Ticket.id)).where(
            Ticket.requester_employee_id == emp.id,
            Ticket.is_deleted.is_(False),
            Ticket.status.notin_(["RESOLVED", "CLOSED"]),
        )
    ).scalar_one()
    return EmployeeOut(
        id=emp.id,
        employee_code=emp.employee_code,
        first_name=emp.first_name,
        last_name=emp.last_name,
        full_name=emp.full_name,
        email=emp.email,
        phone=emp.phone,
        job_title=emp.job_title,
        department_id=emp.department_id,
        department_name=dept_name,
        location=emp.location,
        manager_name=emp.manager_name,
        hire_date=emp.hire_date,
        status=emp.status,
        notes=emp.notes,
        version=emp.version,
        assigned_assets_count=asset_cnt,
        open_tickets_count=open_t_cnt,
        created_at=emp.created_at,
        updated_at=emp.updated_at,
    )


# --- Departments ---
@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    current_user: CurrentUser = Depends(require_permission("employees:read")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Department)
        .where(
            Department.organization_id == current_user.organization_id,
            Department.is_deleted.is_(False),
        )
        .order_by(Department.name.asc())
    ).scalars().all()
    return [_dept_to_out(db, d) for d in rows]


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    existing = db.execute(
        select(Department).where(
            Department.organization_id == current_user.organization_id,
            or_(Department.code == payload.code.upper(), Department.name == payload.name),
            Department.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Department with that code or name already exists.")

    dept = Department(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        code=payload.code.upper().strip(),
        description=payload.description,
        head_name=payload.head_name,
        cost_center=payload.cost_center,
    )
    db.add(dept)
    db.flush()
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="DEPARTMENT_CREATED",
        resource_type="department",
        resource_id=dept.id,
        ip_address=get_client_ip(request),
        details={"name": dept.name, "code": dept.code},
    )
    db.commit()
    db.refresh(dept)
    return _dept_to_out(db, dept)


@router.patch("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: str,
    payload: DepartmentUpdate,
    current_user: CurrentUser = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    dept = db.execute(
        select(Department).where(
            Department.id == dept_id,
            Department.organization_id == current_user.organization_id,
            Department.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        if field == "code" and val:
            val = val.upper().strip()
        setattr(dept, field, val)
    db.commit()
    db.refresh(dept)
    return _dept_to_out(db, dept)


# --- Employees ---
@router.get("/employees", response_model=PaginatedResponse[EmployeeOut])
def list_employees(
    search: Optional[str] = Query(default=None),
    department_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: CurrentUser = Depends(require_permission("employees:read")),
    db: Session = Depends(get_db),
):
    query = select(Employee).where(
        Employee.organization_id == current_user.organization_id,
        Employee.is_deleted.is_(False),
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.where(
            or_(
                Employee.first_name.ilike(like),
                Employee.last_name.ilike(like),
                Employee.email.ilike(like),
                Employee.employee_code.ilike(like),
                Employee.job_title.ilike(like),
            )
        )
    if department_id:
        query = query.where(Employee.department_id == department_id)
    if status_filter:
        query = query.where(Employee.status == status_filter)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = db.execute(
        query.order_by(Employee.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).scalars().all()

    return PaginatedResponse(
        items=[_emp_to_out(db, e) for e in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/employees/{employee_id}")
def get_employee_detail(
    employee_id: str,
    current_user: CurrentUser = Depends(require_permission("employees:read")),
    db: Session = Depends(get_db),
):
    emp = db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.organization_id == current_user.organization_id,
            Employee.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    assets = db.execute(
        select(Asset).where(
            Asset.assigned_employee_id == emp.id,
            Asset.organization_id == current_user.organization_id,
            Asset.is_deleted.is_(False),
        )
    ).scalars().all()
    tickets = db.execute(
        select(Ticket)
        .where(
            Ticket.requester_employee_id == emp.id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
        .order_by(Ticket.created_at.desc())
    ).scalars().all()

    return {
        "employee": _emp_to_out(db, emp),
        "assets": [
            {
                "id": a.id,
                "asset_tag": a.asset_tag,
                "name": a.name,
                "category": a.category,
                "serial_number": a.serial_number,
                "status": a.status,
            }
            for a in assets
        ],
        "tickets": [
            {
                "id": t.id,
                "ticket_number": t.ticket_number,
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in tickets
        ],
    }


@router.post("/employees", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    existing = db.execute(
        select(Employee).where(
            Employee.organization_id == current_user.organization_id,
            or_(
                Employee.employee_code == payload.employee_code.strip(),
                Employee.email == payload.email.lower().strip(),
            ),
            Employee.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=409,
            detail="Employee with that code or email already exists.",
        )

    if payload.department_id:
        dept = db.execute(
            select(Department).where(
                Department.id == payload.department_id,
                Department.organization_id == current_user.organization_id,
                Department.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        if not dept:
            raise HTTPException(status_code=400, detail="Invalid department_id.")

    emp = Employee(
        organization_id=current_user.organization_id,
        department_id=payload.department_id,
        employee_code=payload.employee_code.strip(),
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone,
        job_title=payload.job_title.strip(),
        location=payload.location,
        manager_name=payload.manager_name,
        hire_date=payload.hire_date,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(emp)
    db.flush()
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="EMPLOYEE_CREATED",
        resource_type="employee",
        resource_id=emp.id,
        ip_address=get_client_ip(request),
        details={"employee_code": emp.employee_code, "email": emp.email},
    )
    db.commit()
    db.refresh(emp)
    return _emp_to_out(db, emp)


@router.patch("/employees/{employee_id}", response_model=EmployeeOut)
def update_employee(
    employee_id: str,
    payload: EmployeeUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.organization_id == current_user.organization_id,
            Employee.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if payload.expected_version is not None and emp.version != payload.expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflict detected: server version is {emp.version}, client sent {payload.expected_version}.",
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    if "email" in updates and updates["email"]:
        updates["email"] = updates["email"].lower().strip()
    for field, val in updates.items():
        setattr(emp, field, val)
    emp.version += 1

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="EMPLOYEE_UPDATED",
        resource_type="employee",
        resource_id=emp.id,
        ip_address=get_client_ip(request),
        details={"fields": list(updates.keys())},
    )
    db.commit()
    db.refresh(emp)
    return _emp_to_out(db, emp)


@router.delete("/employees/{employee_id}", response_model=MessageResponse)
def deactivate_employee(
    employee_id: str,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("employees:write")),
    db: Session = Depends(get_db),
):
    emp = db.execute(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.organization_id == current_user.organization_id,
            Employee.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found.")

    emp.is_deleted = True
    emp.deleted_at = datetime.now(timezone.utc)
    emp.status = "INACTIVE"
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="EMPLOYEE_DEACTIVATED",
        resource_type="employee",
        resource_id=emp.id,
        ip_address=get_client_ip(request),
        details={"employee_code": emp.employee_code},
    )
    db.commit()
    return MessageResponse(message=f"Employee {emp.employee_code} deactivated.")
