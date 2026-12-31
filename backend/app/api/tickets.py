"""Ticket management API: lifecycle, SLA, comments, attachments, assignment, history."""
from __future__ import annotations

import hashlib
import math
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_client_ip, get_idempotency_key, require_permission
from app.core.config import get_settings
from app.core.database import get_db
from app.models.assets import Asset
from app.models.directory import Employee, Technician
from app.models.operations import SyncIdempotencyKey
from app.models.tickets import (
    SLAPolicy,
    Ticket,
    TicketAssignment,
    TicketAttachment,
    TicketComment,
    TicketStatusHistory,
)
from app.schemas.all import (
    TicketAssignRequest,
    TicketAttachmentOut,
    TicketCommentCreate,
    TicketCommentOut,
    TicketCreate,
    TicketDetailOut,
    TicketHistoryOut,
    TicketOut,
    TicketUpdate,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.audit import record_audit_event
from app.services.notifications import create_notification
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/tickets", tags=["Tickets"])


def _next_ticket_number(db: Session, org_id: str) -> str:
    count = db.execute(
        select(func.count(Ticket.id)).where(Ticket.organization_id == org_id)
    ).scalar_one()
    return f"OPS-{1001 + int(count)}"


def _ticket_to_out(t: Ticket) -> TicketOut:
    now = datetime.now(timezone.utc)
    sla_breached = t.sla_breached
    if t.sla_due_at and t.status not in ("RESOLVED", "CLOSED"):
        due = t.sla_due_at if t.sla_due_at.tzinfo else t.sla_due_at.replace(tzinfo=timezone.utc)
        if due < now:
            sla_breached = True
    return TicketOut(
        id=t.id,
        ticket_number=t.ticket_number,
        title=t.title,
        description=t.description,
        category=t.category,
        priority=t.priority,
        status=t.status,
        source=t.source,
        requester_employee_id=t.requester_employee_id,
        requester_name=t.requester.full_name if t.requester else None,
        assigned_technician_id=t.assigned_technician_id,
        assigned_technician_name=t.technician.full_name if t.technician else None,
        asset_id=t.asset_id,
        asset_tag=t.asset.asset_tag if t.asset else None,
        sla_due_at=t.sla_due_at,
        first_response_at=t.first_response_at,
        resolved_at=t.resolved_at,
        closed_at=t.closed_at,
        sla_breached=sla_breached,
        resolution_notes=t.resolution_notes,
        version=t.version,
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


@router.get("", response_model=PaginatedResponse[TicketOut])
def list_tickets(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    technician_id: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: CurrentUser = Depends(require_permission("tickets:read")),
    db: Session = Depends(get_db),
):
    query = select(Ticket).where(
        Ticket.organization_id == current_user.organization_id,
        Ticket.is_deleted.is_(False),
    )
    if search:
        like = f"%{search.strip()}%"
        query = query.where(
            or_(
                Ticket.ticket_number.ilike(like),
                Ticket.title.ilike(like),
                Ticket.description.ilike(like),
                Ticket.category.ilike(like),
            )
        )
    if status_filter:
        query = query.where(Ticket.status == status_filter)
    if priority:
        query = query.where(Ticket.priority == priority)
    if category:
        query = query.where(Ticket.category == category)
    if technician_id:
        query = query.where(Ticket.assigned_technician_id == technician_id)

    total = db.execute(select(func.count()).select_from(query.subquery())).scalar_one()
    rows = db.execute(
        query.order_by(Ticket.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).scalars().all()

    return PaginatedResponse(
        items=[_ticket_to_out(t) for t in rows],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{ticket_id}", response_model=TicketDetailOut)
def get_ticket_detail(
    ticket_id: str,
    current_user: CurrentUser = Depends(require_permission("tickets:read")),
    db: Session = Depends(get_db),
):
    t = db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    comments = db.execute(
        select(TicketComment)
        .where(TicketComment.ticket_id == t.id)
        .order_by(TicketComment.created_at.asc())
    ).scalars().all()
    history = db.execute(
        select(TicketStatusHistory)
        .where(TicketStatusHistory.ticket_id == t.id)
        .order_by(TicketStatusHistory.created_at.asc())
    ).scalars().all()
    attachments = db.execute(
        select(TicketAttachment)
        .where(TicketAttachment.ticket_id == t.id)
        .order_by(TicketAttachment.created_at.desc())
    ).scalars().all()

    base = _ticket_to_out(t).model_dump()
    return TicketDetailOut(
        **base,
        comments=[
            TicketCommentOut(
                id=c.id,
                ticket_id=c.ticket_id,
                author_name=c.author_name,
                body=c.body,
                is_internal=c.is_internal,
                created_at=c.created_at,
            )
            for c in comments
        ],
        history=[
            TicketHistoryOut(
                id=h.id,
                from_status=h.from_status,
                to_status=h.to_status,
                changed_by_name=h.changed_by_name,
                note=h.note,
                created_at=h.created_at,
            )
            for h in history
        ],
        attachments=[
            TicketAttachmentOut(
                id=a.id,
                original_filename=a.original_filename,
                content_type=a.content_type,
                size_bytes=a.size_bytes,
                created_at=a.created_at,
            )
            for a in attachments
        ],
    )


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    request: Request,
    idempotency_key: Optional[str] = Depends(get_idempotency_key),
    current_user: CurrentUser = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
):
    if idempotency_key:
        existing_key = db.execute(
            select(SyncIdempotencyKey).where(
                SyncIdempotencyKey.organization_id == current_user.organization_id,
                SyncIdempotencyKey.idempotency_key == idempotency_key,
            )
        ).scalar_one_or_none()
        if existing_key and existing_key.entity_id:
            prev = db.get(Ticket, existing_key.entity_id)
            if prev:
                return _ticket_to_out(prev)

    if payload.requester_employee_id:
        emp = db.execute(
            select(Employee).where(
                Employee.id == payload.requester_employee_id,
                Employee.organization_id == current_user.organization_id,
                Employee.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        if not emp:
            raise HTTPException(status_code=400, detail="Invalid requester_employee_id.")

    if payload.asset_id:
        asset = db.execute(
            select(Asset).where(
                Asset.id == payload.asset_id,
                Asset.organization_id == current_user.organization_id,
                Asset.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        if not asset:
            raise HTTPException(status_code=400, detail="Invalid asset_id.")

    initial_status = "OPEN"
    if payload.assigned_technician_id:
        tech = db.execute(
            select(Technician).where(
                Technician.id == payload.assigned_technician_id,
                Technician.organization_id == current_user.organization_id,
                Technician.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        if not tech:
            raise HTTPException(status_code=400, detail="Invalid assigned_technician_id.")
        initial_status = "ASSIGNED"

    sla = db.execute(
        select(SLAPolicy).where(
            SLAPolicy.organization_id == current_user.organization_id,
            SLAPolicy.priority == payload.priority,
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    sla_due = now + timedelta(minutes=sla.resolution_minutes if sla else 720)

    ticket = Ticket(
        organization_id=current_user.organization_id,
        ticket_number=_next_ticket_number(db, current_user.organization_id),
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category.strip(),
        priority=payload.priority,
        status=initial_status,
        source=payload.source,
        requester_employee_id=payload.requester_employee_id,
        created_by_user_id=current_user.id,
        assigned_technician_id=payload.assigned_technician_id,
        asset_id=payload.asset_id,
        sla_policy_id=sla.id if sla else None,
        sla_due_at=sla_due,
    )
    db.add(ticket)
    db.flush()

    db.add(
        TicketStatusHistory(
            organization_id=current_user.organization_id,
            ticket_id=ticket.id,
            changed_by_user_id=current_user.id,
            changed_by_name=current_user.full_name,
            from_status=None,
            to_status=initial_status,
            note="Ticket created",
        )
    )
    if payload.assigned_technician_id:
        db.add(
            TicketAssignment(
                organization_id=current_user.organization_id,
                ticket_id=ticket.id,
                technician_id=payload.assigned_technician_id,
                assigned_by_user_id=current_user.id,
                assigned_at=now,
            )
        )

    create_notification(
        db,
        organization_id=current_user.organization_id,
        title=f"New Ticket {ticket.ticket_number}",
        message=f"[{ticket.priority}] {ticket.title}",
        category="TICKET",
        severity="WARNING" if ticket.priority in ("HIGH", "CRITICAL") else "INFO",
        entity_type="ticket",
        entity_id=ticket.id,
    )
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="TICKET_CREATED",
        resource_type="ticket",
        resource_id=ticket.ticket_number,
        ip_address=get_client_ip(request),
        details={"priority": ticket.priority, "category": ticket.category},
    )
    if idempotency_key:
        db.add(
            SyncIdempotencyKey(
                organization_id=current_user.organization_id,
                idempotency_key=idempotency_key,
                operation="CREATE_TICKET",
                entity_type="ticket",
                entity_id=ticket.id,
                status_code=201,
            )
        )
    db.commit()
    db.refresh(ticket)
    ws_manager.broadcast_sync(
        current_user.organization_id,
        "ticket.updated",
        {"id": ticket.id, "ticket_number": ticket.ticket_number, "status": ticket.status},
    )
    return _ticket_to_out(ticket)


@router.patch("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
):
    ticket = db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    if payload.expected_version is not None and ticket.version != payload.expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflict detected: server version is {ticket.version}, client sent {payload.expected_version}.",
        )

    now = datetime.now(timezone.utc)
    old_status = ticket.status
    updates = payload.model_dump(exclude_unset=True, exclude={"expected_version"})

    for field, value in updates.items():
        setattr(ticket, field, value)
    ticket.version += 1

    if "status" in updates and updates["status"] != old_status:
        new_status = updates["status"]
        if new_status == "RESOLVED" and ticket.resolved_at is None:
            ticket.resolved_at = now
            if ticket.assigned_technician_id:
                tech = db.get(Technician, ticket.assigned_technician_id)
                if tech:
                    tech.resolved_count += 1
        if new_status == "CLOSED" and ticket.closed_at is None:
            ticket.closed_at = now
        if ticket.first_response_at is None and new_status != "OPEN":
            ticket.first_response_at = now

        db.add(
            TicketStatusHistory(
                organization_id=current_user.organization_id,
                ticket_id=ticket.id,
                changed_by_user_id=current_user.id,
                changed_by_name=current_user.full_name,
                from_status=old_status,
                to_status=new_status,
                note=payload.resolution_notes or f"Status transitioned from {old_status} to {new_status}",
            )
        )
        create_notification(
            db,
            organization_id=current_user.organization_id,
            title=f"Ticket {ticket.ticket_number} -> {new_status}",
            message=f"{ticket.title} updated by {current_user.full_name}.",
            category="TICKET",
            severity="INFO",
            entity_type="ticket",
            entity_id=ticket.id,
        )

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="TICKET_UPDATED",
        resource_type="ticket",
        resource_id=ticket.ticket_number,
        ip_address=get_client_ip(request),
        details={"fields": list(updates.keys()), "from_status": old_status, "to_status": ticket.status},
    )
    db.commit()
    db.refresh(ticket)
    ws_manager.broadcast_sync(
        current_user.organization_id,
        "ticket.updated",
        {"id": ticket.id, "ticket_number": ticket.ticket_number, "status": ticket.status},
    )
    return _ticket_to_out(ticket)


@router.post("/{ticket_id}/assign", response_model=TicketOut)
def assign_ticket(
    ticket_id: str,
    payload: TicketAssignRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("tickets:assign")),
    db: Session = Depends(get_db),
):
    ticket = db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    tech = db.execute(
        select(Technician).where(
            Technician.id == payload.technician_id,
            Technician.organization_id == current_user.organization_id,
            Technician.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not tech:
        raise HTTPException(status_code=404, detail="Technician not found.")

    now = datetime.now(timezone.utc)
    # Close previous active assignments
    prev_assignments = db.execute(
        select(TicketAssignment).where(
            TicketAssignment.ticket_id == ticket.id,
            TicketAssignment.unassigned_at.is_(None),
        )
    ).scalars().all()
    for pa in prev_assignments:
        pa.unassigned_at = now

    db.add(
        TicketAssignment(
            organization_id=current_user.organization_id,
            ticket_id=ticket.id,
            technician_id=tech.id,
            assigned_by_user_id=current_user.id,
            assigned_at=now,
            notes=payload.notes,
        )
    )
    old_status = ticket.status
    ticket.assigned_technician_id = tech.id
    if ticket.status == "OPEN":
        ticket.status = "ASSIGNED"
    if ticket.first_response_at is None:
        ticket.first_response_at = now
    ticket.version += 1

    db.add(
        TicketStatusHistory(
            organization_id=current_user.organization_id,
            ticket_id=ticket.id,
            changed_by_user_id=current_user.id,
            changed_by_name=current_user.full_name,
            from_status=old_status,
            to_status=ticket.status,
            note=f"Assigned to technician {tech.full_name}",
        )
    )
    create_notification(
        db,
        organization_id=current_user.organization_id,
        title=f"Ticket Assigned: {ticket.ticket_number}",
        message=f"Assigned to {tech.full_name} ({tech.tier}).",
        category="TICKET",
        severity="INFO",
        entity_type="ticket",
        entity_id=ticket.id,
    )
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="TICKET_ASSIGNED",
        resource_type="ticket",
        resource_id=ticket.ticket_number,
        ip_address=get_client_ip(request),
        details={"technician": tech.full_name},
    )
    db.commit()
    db.refresh(ticket)
    ws_manager.broadcast_sync(
        current_user.organization_id,
        "ticket.updated",
        {"id": ticket.id, "ticket_number": ticket.ticket_number, "status": ticket.status},
    )
    return _ticket_to_out(ticket)


@router.post("/{ticket_id}/comments", response_model=TicketCommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    ticket_id: str,
    payload: TicketCommentCreate,
    current_user: CurrentUser = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
):
    ticket = db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    comment = TicketComment(
        organization_id=current_user.organization_id,
        ticket_id=ticket.id,
        author_user_id=current_user.id,
        author_name=current_user.full_name,
        body=payload.body.strip(),
        is_internal=payload.is_internal,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return TicketCommentOut(
        id=comment.id,
        ticket_id=comment.ticket_id,
        author_name=comment.author_name,
        body=comment.body,
        is_internal=comment.is_internal,
        created_at=comment.created_at,
    )


@router.post("/{ticket_id}/attachments", response_model=TicketAttachmentOut, status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    ticket_id: str,
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    ticket = db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    raw_name = Path(file.filename or "attachment").name
    ext = Path(raw_name).suffix.lower()
    if ext not in settings.allowed_extensions_set:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{ext}' is not allowed. Allowed: {', '.join(sorted(settings.allowed_extensions_set))}",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {settings.max_upload_size_mb} MB.",
        )

    stored_name = f"{uuid.uuid4().hex}{ext}"
    upload_root = Path(settings.upload_dir).resolve()
    upload_root.mkdir(parents=True, exist_ok=True)
    dest = (upload_root / stored_name).resolve()
    if not str(dest).startswith(str(upload_root)):
        raise HTTPException(status_code=400, detail="Invalid upload path.")

    dest.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()

    att = TicketAttachment(
        organization_id=current_user.organization_id,
        ticket_id=ticket.id,
        uploaded_by_user_id=current_user.id,
        original_filename=raw_name,
        stored_filename=stored_name,
        content_type=file.content_type or "application/octet-stream",
        size_bytes=len(content),
        sha256_hash=digest,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return TicketAttachmentOut(
        id=att.id,
        original_filename=att.original_filename,
        content_type=att.content_type,
        size_bytes=att.size_bytes,
        created_at=att.created_at,
    )


@router.get("/{ticket_id}/attachments/{attachment_id}")
def download_attachment(
    ticket_id: str,
    attachment_id: str,
    current_user: CurrentUser = Depends(require_permission("tickets:read")),
    db: Session = Depends(get_db),
):
    att = db.execute(
        select(TicketAttachment).where(
            TicketAttachment.id == attachment_id,
            TicketAttachment.ticket_id == ticket_id,
            TicketAttachment.organization_id == current_user.organization_id,
        )
    ).scalar_one_or_none()
    if not att:
        raise HTTPException(status_code=404, detail="Attachment not found.")

    settings = get_settings()
    upload_root = Path(settings.upload_dir).resolve()
    target = (upload_root / att.stored_filename).resolve()
    if not str(target).startswith(str(upload_root)) or not target.exists():
        raise HTTPException(status_code=404, detail="Attachment file missing on server.")

    return FileResponse(path=str(target), filename=att.original_filename, media_type=att.content_type)


@router.delete("/{ticket_id}", response_model=MessageResponse)
def delete_ticket(
    ticket_id: str,
    request: Request,
    current_user: CurrentUser = Depends(require_permission("tickets:delete")),
    db: Session = Depends(get_db),
):
    ticket = db.execute(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.organization_id == current_user.organization_id,
            Ticket.is_deleted.is_(False),
        )
    ).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")

    ticket.is_deleted = True
    ticket.deleted_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        action="TICKET_DELETED",
        resource_type="ticket",
        resource_id=ticket.ticket_number,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return MessageResponse(message=f"Ticket {ticket.ticket_number} deleted.")
