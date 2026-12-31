"""Offline synchronization batch replay API with idempotency & conflict detection."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, List, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_permission
from app.core.database import get_db
from app.models.directory import Employee
from app.models.operations import SyncIdempotencyKey
from app.models.tickets import SLAPolicy, Ticket, TicketStatusHistory

router = APIRouter(prefix="/sync", tags=["Offline Sync"])


class SyncOperation(BaseModel):
    idempotency_key: str = Field(min_length=4, max_length=128)
    operation: Literal["CREATE_TICKET", "UPDATE_TICKET_STATUS", "UPDATE_EMPLOYEE"]
    entity_id: Optional[str] = None
    expected_version: Optional[int] = None
    payload: dict[str, Any]


class SyncPushRequest(BaseModel):
    operations: List[SyncOperation] = Field(default_factory=list, max_length=100)


@router.post("/push")
def sync_push(
    body: SyncPushRequest,
    current_user: CurrentUser = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
):
    results = []
    org_id = current_user.organization_id

    for op in body.operations:
        existing_key = db.execute(
            select(SyncIdempotencyKey).where(
                SyncIdempotencyKey.organization_id == org_id,
                SyncIdempotencyKey.idempotency_key == op.idempotency_key,
            )
        ).scalar_one_or_none()
        if existing_key:
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "DUPLICATE_SKIPPED",
                    "entity_id": existing_key.entity_id,
                }
            )
            continue

        if op.operation == "CREATE_TICKET":
            title = str(op.payload.get("title", "")).strip()
            desc = str(op.payload.get("description", "")).strip()
            if len(title) < 3 or len(desc) < 5:
                results.append(
                    {
                        "idempotency_key": op.idempotency_key,
                        "status": "FAILED",
                        "reason": "Invalid ticket title or description.",
                    }
                )
                continue
            prio = str(op.payload.get("priority", "MEDIUM")).upper()
            if prio not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
                prio = "MEDIUM"
            sla = db.execute(
                select(SLAPolicy).where(SLAPolicy.organization_id == org_id, SLAPolicy.priority == prio)
            ).scalar_one_or_none()
            count = db.execute(select(func.count(Ticket.id)).where(Ticket.organization_id == org_id)).scalar_one()
            ticket = Ticket(
                organization_id=org_id,
                ticket_number=f"OPS-{1001 + int(count)}",
                title=title,
                description=desc,
                category=str(op.payload.get("category", "General")),
                priority=prio,
                status="OPEN",
                source="OFFLINE_SYNC",
                created_by_user_id=current_user.id,
                sla_policy_id=sla.id if sla else None,
                sla_due_at=datetime.now(timezone.utc) + timedelta(minutes=sla.resolution_minutes if sla else 720),
            )
            db.add(ticket)
            db.flush()
            db.add(
                TicketStatusHistory(
                    organization_id=org_id,
                    ticket_id=ticket.id,
                    changed_by_user_id=current_user.id,
                    changed_by_name=current_user.full_name,
                    from_status=None,
                    to_status="OPEN",
                    note="Created offline and synchronized",
                )
            )
            db.add(
                SyncIdempotencyKey(
                    organization_id=org_id,
                    idempotency_key=op.idempotency_key,
                    operation=op.operation,
                    entity_type="ticket",
                    entity_id=ticket.id,
                    status_code=201,
                    response_json=json.dumps({"ticket_number": ticket.ticket_number}),
                )
            )
            db.commit()
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "APPLIED",
                    "entity_id": ticket.id,
                    "ticket_number": ticket.ticket_number,
                }
            )
            continue

        if op.operation == "UPDATE_TICKET_STATUS":
            ticket = db.execute(
                select(Ticket).where(
                    Ticket.id == op.entity_id,
                    Ticket.organization_id == org_id,
                    Ticket.is_deleted.is_(False),
                )
            ).scalar_one_or_none()
            if not ticket:
                results.append(
                    {"idempotency_key": op.idempotency_key, "status": "FAILED", "reason": "Ticket not found."}
                )
                continue
            if op.expected_version is not None and ticket.version != op.expected_version:
                results.append(
                    {
                        "idempotency_key": op.idempotency_key,
                        "status": "CONFLICT",
                        "server_version": ticket.version,
                        "client_version": op.expected_version,
                        "server_status": ticket.status,
                    }
                )
                continue
            new_status = str(op.payload.get("status", "")).upper()
            if new_status not in ("OPEN", "ASSIGNED", "IN_PROGRESS", "ON_HOLD", "RESOLVED", "CLOSED"):
                results.append(
                    {"idempotency_key": op.idempotency_key, "status": "FAILED", "reason": "Invalid status."}
                )
                continue
            old = ticket.status
            ticket.status = new_status
            ticket.version += 1
            db.add(
                TicketStatusHistory(
                    organization_id=org_id,
                    ticket_id=ticket.id,
                    changed_by_user_id=current_user.id,
                    changed_by_name=current_user.full_name,
                    from_status=old,
                    to_status=new_status,
                    note="Synchronized offline status update",
                )
            )
            db.add(
                SyncIdempotencyKey(
                    organization_id=org_id,
                    idempotency_key=op.idempotency_key,
                    operation=op.operation,
                    entity_type="ticket",
                    entity_id=ticket.id,
                    status_code=200,
                )
            )
            db.commit()
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "APPLIED",
                    "entity_id": ticket.id,
                    "new_version": ticket.version,
                }
            )
            continue

        if op.operation == "UPDATE_EMPLOYEE":
            emp = db.execute(
                select(Employee).where(
                    Employee.id == op.entity_id,
                    Employee.organization_id == org_id,
                    Employee.is_deleted.is_(False),
                )
            ).scalar_one_or_none()
            if not emp:
                results.append(
                    {"idempotency_key": op.idempotency_key, "status": "FAILED", "reason": "Employee not found."}
                )
                continue
            if op.expected_version is not None and emp.version != op.expected_version:
                results.append(
                    {
                        "idempotency_key": op.idempotency_key,
                        "status": "CONFLICT",
                        "server_version": emp.version,
                        "client_version": op.expected_version,
                    }
                )
                continue
            for field in ("phone", "location", "job_title", "status"):
                if field in op.payload:
                    setattr(emp, field, op.payload[field])
            emp.version += 1
            db.add(
                SyncIdempotencyKey(
                    organization_id=org_id,
                    idempotency_key=op.idempotency_key,
                    operation=op.operation,
                    entity_type="employee",
                    entity_id=emp.id,
                    status_code=200,
                )
            )
            db.commit()
            results.append(
                {
                    "idempotency_key": op.idempotency_key,
                    "status": "APPLIED",
                    "entity_id": emp.id,
                    "new_version": emp.version,
                }
            )

    return {
        "server_time": datetime.now(timezone.utc).isoformat(),
        "results": results,
    }
