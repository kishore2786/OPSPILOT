"""Reports & real exports API (CSV, Excel XLSX, PDF via ReportLab)."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_permission
from app.core.database import get_db
from app.models.assets import Asset
from app.models.directory import Employee, Technician
from app.models.tickets import Ticket

router = APIRouter(prefix="/reports", tags=["Reports"])

ReportType = Literal["tickets", "employees", "assets", "technicians"]


def _fetch_report_rows(
    db: Session, org_id: str, report_type: ReportType
) -> tuple[str, list[str], list[list[str]]]:
    if report_type == "tickets":
        rows = db.execute(
            select(Ticket)
            .where(Ticket.organization_id == org_id, Ticket.is_deleted.is_(False))
            .order_by(Ticket.created_at.desc())
        ).scalars().all()
        return (
            "Support Tickets Report",
            ["Ticket #", "Title", "Category", "Priority", "Status", "Requester", "Technician", "SLA Breached", "Created"],
            [
                [
                    t.ticket_number,
                    t.title,
                    t.category,
                    t.priority,
                    t.status,
                    t.requester.full_name if t.requester else "-",
                    t.technician.full_name if t.technician else "Unassigned",
                    "YES" if t.sla_breached else "NO",
                    t.created_at.strftime("%Y-%m-%d %H:%M"),
                ]
                for t in rows
            ],
        )
    if report_type == "employees":
        rows = db.execute(
            select(Employee)
            .where(Employee.organization_id == org_id, Employee.is_deleted.is_(False))
            .order_by(Employee.employee_code.asc())
        ).scalars().all()
        return (
            "Employees Directory Report",
            ["Code", "Full Name", "Email", "Job Title", "Department", "Location", "Status"],
            [
                [
                    e.employee_code,
                    e.full_name,
                    e.email,
                    e.job_title,
                    e.department.name if e.department else "-",
                    e.location or "-",
                    e.status,
                ]
                for e in rows
            ],
        )
    if report_type == "assets":
        rows = db.execute(
            select(Asset)
            .where(Asset.organization_id == org_id, Asset.is_deleted.is_(False))
            .order_by(Asset.asset_tag.asc())
        ).scalars().all()
        return (
            "Hardware Assets Report",
            ["Asset Tag", "Name", "Category", "Serial #", "Status", "Assigned To", "Cost ($)", "Warranty Expiry"],
            [
                [
                    a.asset_tag,
                    a.name,
                    a.category,
                    a.serial_number,
                    a.status,
                    a.assigned_employee.full_name if a.assigned_employee else "Pool",
                    f"{a.purchase_cost:.2f}" if a.purchase_cost is not None else "-",
                    str(a.warranty_expiry) if a.warranty_expiry else "-",
                ]
                for a in rows
            ],
        )
    # technicians
    rows = db.execute(
        select(Technician)
        .where(Technician.organization_id == org_id, Technician.is_deleted.is_(False))
        .order_by(Technician.full_name.asc())
    ).scalars().all()
    data = []
    for tech in rows:
        active = db.execute(
            select(func.count(Ticket.id)).where(
                Ticket.organization_id == org_id,
                Ticket.assigned_technician_id == tech.id,
                Ticket.is_deleted.is_(False),
                Ticket.status.notin_(["RESOLVED", "CLOSED"]),
            )
        ).scalar_one()
        data.append(
            [
                tech.full_name,
                tech.email,
                tech.tier,
                tech.specialization,
                tech.availability_status,
                str(active),
                str(tech.resolved_count),
                f"{tech.avg_resolution_hours:.1f}h",
            ]
        )
    return (
        "Technician Performance Report",
        ["Name", "Email", "Tier", "Specialization", "Availability", "Active Tickets", "Resolved", "Avg Resolution"],
        data,
    )


@router.get("/summary")
def get_reports_summary(
    current_user: CurrentUser = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    by_status = db.execute(
        select(Ticket.status, func.count(Ticket.id))
        .where(Ticket.organization_id == org_id, Ticket.is_deleted.is_(False))
        .group_by(Ticket.status)
    ).all()
    by_category = db.execute(
        select(Ticket.category, func.count(Ticket.id))
        .where(Ticket.organization_id == org_id, Ticket.is_deleted.is_(False))
        .group_by(Ticket.category)
    ).all()
    by_asset_cat = db.execute(
        select(Asset.category, func.count(Asset.id), func.coalesce(func.sum(Asset.purchase_cost), 0))
        .where(Asset.organization_id == org_id, Asset.is_deleted.is_(False))
        .group_by(Asset.category)
    ).all()
    techs = db.execute(
        select(Technician).where(
            Technician.organization_id == org_id, Technician.is_deleted.is_(False)
        )
    ).scalars().all()
    return {
        "tickets_by_status": [{"name": k, "value": v} for k, v in by_status],
        "tickets_by_category": [{"name": k, "value": v} for k, v in by_category],
        "assets_by_category": [
            {"category": k, "count": c, "total_value": round(float(val), 2)}
            for k, c, val in by_asset_cat
        ],
        "technician_performance": [
            {
                "name": t.full_name,
                "tier": t.tier,
                "resolved_count": t.resolved_count,
                "avg_resolution_hours": round(t.avg_resolution_hours, 1),
            }
            for t in techs
        ],
    }


@router.get("/export/{report_type}")
def export_report(
    report_type: ReportType,
    fmt: Literal["csv", "xlsx", "pdf"] = Query(default="csv", alias="format"),
    current_user: CurrentUser = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
):
    title, headers, rows = _fetch_report_rows(db, current_user.organization_id, report_type)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_filename = f"opspilot_{report_type}_{stamp}"

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        data = buf.getvalue().encode("utf-8-sig")
        return StreamingResponse(
            io.BytesIO(data),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{base_filename}.csv"'},
        )

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = report_type.capitalize()
        ws.append(headers)
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for col_idx, _ in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
        for row in rows:
            ws.append(row)
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(42, max_len + 4)
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        return StreamingResponse(
            out,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{base_filename}.xlsx"'},
        )

    # PDF export via ReportLab
    pdf_buf = io.BytesIO()
    doc = SimpleDocTemplate(pdf_buf, pagesize=landscape(letter), topMargin=32, bottomMargin=32)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"OPSPILOT — {title}", styles["Title"]),
        Paragraph(
            f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by {current_user.full_name}",
            styles["Normal"],
        ),
        Spacer(1, 16),
    ]
    table_data = [headers] + [[str(c)[:34] for c in r] for r in rows]
    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    pdf_buf.seek(0)
    return StreamingResponse(
        pdf_buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{base_filename}.pdf"'},
    )
