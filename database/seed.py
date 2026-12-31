"""Idempotent database seed script for OPSPILOT development & demo environment."""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.assets import (
    Asset,
    AssetAssignment,
    AssetMaintenance,
    SoftwareLicense,
    SoftwareProduct,
)
from app.models.directory import Department, Employee, Technician
from app.models.identity import Organization, User, UserRole
from app.models.operations import AuditLog, DeviceHeartbeat, Notification
from app.models.tickets import (
    SLAPolicy,
    Ticket,
    TicketAssignment,
    TicketComment,
    TicketStatusHistory,
)
from app.services.rbac import ensure_permissions_and_roles


def seed_database(db: Session, *, include_demo_data: bool = True) -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    today = date.today()

    # 1. Organization
    org = db.execute(
        select(Organization).where(Organization.slug == "opspilot-enterprise")
    ).scalar_one_or_none()
    if org is None:
        org = Organization(
            name="OPSPILOT Enterprise Labs",
            slug="opspilot-enterprise",
            domain="opspilot.io",
            industry="Information Technology",
            phone="+1-800-555-0199",
            email="it-ops@opspilot.io",
            address="100 Innovation Parkway, Suite 400, Bengaluru",
            timezone="Asia/Kolkata",
        )
        db.add(org)
        db.flush()

    # 2. Roles & Permissions
    roles = ensure_permissions_and_roles(db, org.id)

    # 3. Demo Admin & Users (DEVELOPMENT ONLY)
    admin_email = settings.demo_admin_email.lower()
    admin_password = settings.demo_admin_password
    if os.getenv("ENVIRONMENT", settings.environment).lower() == "production" and admin_password.startswith("CHANGE_ME"):
        raise RuntimeError("Refusing to seed default password in production mode.")

    def _ensure_user(email: str, full_name: str, password: str, job_title: str, role_name: str) -> User:
        user = db.execute(
            select(User).where(User.organization_id == org.id, User.email == email.lower())
        ).scalar_one_or_none()
        if user is None:
            user = User(
                organization_id=org.id,
                email=email.lower(),
                full_name=full_name,
                password_hash=hash_password(password),
                job_title=job_title,
                is_active=True,
                must_change_password=False,
                theme_preference="dark",
            )
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role_id=roles[role_name].id))
            db.flush()
        return user

    admin_user = _ensure_user(admin_email, "Kishore M.", admin_password, "Principal IT Operations Lead", "ADMIN")
    manager_user = _ensure_user("manager@opspilot.io", "Priya Nair", "Manager@2026!", "IT Service Manager", "IT_MANAGER")
    tech_user = _ensure_user("tech@opspilot.io", "Rohan Verma", "TechUser@2026!", "Senior Systems Engineer", "TECHNICIAN")
    auditor_user = _ensure_user("auditor@opspilot.io", "Meera Iyer", "Auditor@2026!", "Security Compliance Auditor", "AUDITOR")

    # 4. SLA Policies
    sla_defaults = [
        ("Critical SLA (15m / 2h)", "CRITICAL", 15, 120),
        ("High SLA (30m / 4h)", "HIGH", 30, 240),
        ("Medium SLA (2h / 12h)", "MEDIUM", 120, 720),
        ("Low SLA (8h / 48h)", "LOW", 480, 2880),
    ]
    sla_map: dict[str, SLAPolicy] = {}
    for name, priority, resp, resol in sla_defaults:
        policy = db.execute(
            select(SLAPolicy).where(SLAPolicy.organization_id == org.id, SLAPolicy.priority == priority)
        ).scalar_one_or_none()
        if policy is None:
            policy = SLAPolicy(
                organization_id=org.id,
                name=name,
                priority=priority,
                response_minutes=resp,
                resolution_minutes=resol,
            )
            db.add(policy)
            db.flush()
        sla_map[priority] = policy

    if not include_demo_data:
        db.commit()
        return

    # 5. Check if demo records already exist
    existing_dept = db.execute(
        select(Department).where(Department.organization_id == org.id)
    ).first()
    if existing_dept is not None:
        db.commit()
        return

    # Departments
    dept_specs = [
        ("Engineering", "ENG", "Core product engineering and DevOps", "Arjun Rao", "CC-100"),
        ("IT Operations", "OPS", "Infrastructure, service desk, and security", "Kishore M.", "CC-200"),
        ("Finance", "FIN", "Accounting, payroll, and procurement", "Ananya Sharma", "CC-300"),
        ("Human Resources", "HRD", "People operations and talent acquisition", "Divya Menon", "CC-400"),
        ("Sales & Growth", "SLS", "Enterprise sales and customer success", "Vikram Desai", "CC-500"),
    ]
    depts: dict[str, Department] = {}
    for name, code, desc, head, cc in dept_specs:
        d = Department(
            organization_id=org.id, name=name, code=code, description=desc, head_name=head, cost_center=cc
        )
        db.add(d)
        db.flush()
        depts[code] = d

    # Employees
    emp_specs = [
        ("EMP-1001", "Kishore", "M.", "kishore.m@opspilot.io", "+91-98400-10001", "Principal IT Architect", "OPS", "Bengaluru HQ", "Board", 540),
        ("EMP-1002", "Priya", "Nair", "priya.nair@opspilot.io", "+91-98400-10002", "IT Service Manager", "OPS", "Bengaluru HQ", "Kishore M.", 480),
        ("EMP-1003", "Rohan", "Verma", "rohan.verma@opspilot.io", "+91-98400-10003", "Senior Systems Engineer", "OPS", "Bengaluru HQ", "Priya Nair", 410),
        ("EMP-1004", "Arjun", "Rao", "arjun.rao@opspilot.io", "+91-98400-10004", "VP Engineering", "ENG", "Bengaluru HQ", "Board", 620),
        ("EMP-1005", "Sneha", "Kulkarni", "sneha.k@opspilot.io", "+91-98400-10005", "Staff Backend Engineer", "ENG", "Pune Hub", "Arjun Rao", 365),
        ("EMP-1006", "Karthik", "Subramanian", "karthik.s@opspilot.io", "+91-98400-10006", "Frontend Lead", "ENG", "Chennai Hub", "Arjun Rao", 300),
        ("EMP-1007", "Ananya", "Sharma", "ananya.s@opspilot.io", "+91-98400-10007", "Finance Controller", "FIN", "Mumbai HQ", "Board", 520),
        ("EMP-1008", "Siddharth", "Joshi", "siddharth.j@opspilot.io", "+91-98400-10008", "Financial Analyst", "FIN", "Mumbai HQ", "Ananya Sharma", 210),
        ("EMP-1009", "Divya", "Menon", "divya.m@opspilot.io", "+91-98400-10009", "HR Director", "HRD", "Bengaluru HQ", "Board", 450),
        ("EMP-1010", "Vikram", "Desai", "vikram.d@opspilot.io", "+91-98400-10010", "Enterprise Account Exec", "SLS", "Hyderabad Hub", "Board", 275),
        ("EMP-1011", "Neha", "Kapoor", "neha.k@opspilot.io", "+91-98400-10011", "Customer Success Lead", "SLS", "Delhi Hub", "Vikram Desai", 190),
        ("EMP-1012", "Adithya", "Bhat", "adithya.b@opspilot.io", "+91-98400-10012", "DevSecOps Engineer", "ENG", "Bengaluru HQ", "Arjun Rao", 150),
    ]
    employees: list[Employee] = []
    for code, fn, ln, email, phone, title, dcode, loc, mgr, days_ago in emp_specs:
        emp = Employee(
            organization_id=org.id,
            department_id=depts[dcode].id,
            employee_code=code,
            first_name=fn,
            last_name=ln,
            email=email,
            phone=phone,
            job_title=title,
            location=loc,
            manager_name=mgr,
            hire_date=today - timedelta(days=days_ago),
            status="ACTIVE" if code != "EMP-1008" else "ON_LEAVE",
        )
        db.add(emp)
        db.flush()
        employees.append(emp)

    # Technicians
    tech_specs = [
        ("Rohan Verma", "rohan.verma@opspilot.io", "+91-98400-10003", "Windows & Endpoint Security", "Windows 11,Intune,Active Directory,PowerShell,Networking", "L3", "AVAILABLE", 10, 42, 3.2, tech_user.id),
        ("Meera Krishnan", "meera.k@opspilot.io", "+91-98400-20001", "Network & VPN Infrastructure", "Cisco,WireGuard,DNS,Firewalls,Wi-Fi", "L2", "BUSY", 8, 31, 4.8, None),
        ("Deepak Shetty", "deepak.s@opspilot.io", "+91-98400-20002", "Cloud & Identity Access", "Azure AD,AWS,SSO,Docker,Linux", "L3", "AVAILABLE", 12, 54, 2.7, None),
        ("Tanvi Patel", "tanvi.p@opspilot.io", "+91-98400-20003", "Hardware & Service Desk", "Laptops,Printers,MacOS,Peripherals,MDM", "L1", "AVAILABLE", 12, 68, 1.9, None),
    ]
    technicians: list[Technician] = []
    for name, email, phone, spec, skills, tier, avail, max_t, res_cnt, avg_h, uid in tech_specs:
        tech = Technician(
            organization_id=org.id,
            user_id=uid,
            full_name=name,
            email=email,
            phone=phone,
            specialization=spec,
            skills_csv=skills,
            tier=tier,
            availability_status=avail,
            max_concurrent_tickets=max_t,
            resolved_count=res_cnt,
            avg_resolution_hours=avg_h,
        )
        db.add(tech)
        db.flush()
        technicians.append(tech)

    # Hardware Assets
    asset_specs = [
        ("OPS-LPT-001", "SN-DL-9440-X1", "Dell Latitude 9440", "WS-ENG-001", "Laptop", "Dell", "Latitude 9440", "ASSIGNED", "OPS", employees[0].id, "Windows 11 Pro", "Intel Core i7-1365U", 32, 1000, 2150.0, 420, 310),
        ("OPS-LPT-002", "SN-DL-7440-A2", "Dell Latitude 7440", "WS-ENG-002", "Laptop", "Dell", "Latitude 7440", "ASSIGNED", "ENG", employees[4].id, "Windows 11 Pro", "Intel Core i7-1355U", 32, 1000, 1890.0, 300, 420),
        ("OPS-LPT-003", "SN-LN-X1C-B3", "ThinkPad X1 Carbon Gen 11", "WS-ENG-003", "Laptop", "Lenovo", "X1 Carbon G11", "ASSIGNED", "ENG", employees[5].id, "Windows 11 Pro", "Intel Core i7-1365U", 16, 512, 1980.0, 540, 25),
        ("OPS-LPT-004", "SN-HP-EB840-C4", "HP EliteBook 840 G10", "WS-FIN-001", "Laptop", "HP", "EliteBook 840 G10", "ASSIGNED", "FIN", employees[6].id, "Windows 11 Pro", "Intel Core i5-1345U", 16, 512, 1520.0, 210, 520),
        ("OPS-LPT-005", "SN-MB-P14-D5", "MacBook Pro 14 M3", "WS-SLS-001", "Laptop", "Apple", "MacBook Pro 14", "ASSIGNED", "SLS", employees[9].id, "macOS 15", "Apple M3 Pro", 18, 512, 2399.0, 150, 215),
        ("OPS-SRV-001", "SN-DL-R750-S1", "PowerEdge R750 Primary", "SRV-CORE-01", "Server", "Dell", "PowerEdge R750", "ASSIGNED", "OPS", None, "Windows Server 2022", "2x Xeon Gold 6338", 128, 8000, 9450.0, 610, 480),
        ("OPS-SRV-002", "SN-HP-DL380-S2", "ProLiant DL380 Backup", "SRV-BKP-02", "Server", "HPE", "ProLiant DL380", "ASSIGNED", "OPS", None, "Ubuntu 24.04 LTS", "2x Xeon Silver 4314", 64, 16000, 6800.0, 490, 18),
        ("OPS-NET-001", "SN-CS-C9300-N1", "Cisco Catalyst 9300 Switch", "NET-SW-01", "Network", "Cisco", "Catalyst 9300-48P", "ASSIGNED", "OPS", None, "IOS XE 17.9", "Quad-Core ARM", 8, 16, 4200.0, 720, 360),
        ("OPS-WKS-001", "SN-LN-P360-W1", "ThinkStation P360 Ultra", "WS-DEV-009", "Desktop", "Lenovo", "P360 Ultra", "IN_MAINTENANCE", "ENG", employees[11].id, "Windows 11 Pro", "Intel Core i9-12900", 64, 2000, 2790.0, 380, 120),
        ("OPS-LPT-006", "SN-DL-5440-P1", "Dell Latitude 5440 Pool", "WS-POOL-01", "Laptop", "Dell", "Latitude 5440", "AVAILABLE", "OPS", None, "Windows 11 Pro", "Intel Core i5-1335U", 16, 512, 1340.0, 60, 1035),
        ("OPS-MON-001", "SN-DL-U2723-M1", "Dell UltraSharp 27 4K", "MON-HR-001", "Monitor", "Dell", "U2723QE", "ASSIGNED", "HRD", employees[8].id, "N/A", "IPS Black", None, None, 649.0, 280, 815),
        ("OPS-PRT-001", "SN-HP-LJ500-P1", "HP LaserJet Enterprise M507", "PRT-HQ-01", "Printer", "HP", "M507dn", "RETIRED", "FIN", None, "Firmware 5.7", "Embedded", None, None, 790.0, 1180, -90),
    ]
    assets: list[Asset] = []
    for tag, serial, name, host, cat, mfg, model, status, dcode, emp_id, os_name, cpu, ram, sto, cost, buy_ago, war_in in asset_specs:
        a = Asset(
            organization_id=org.id,
            department_id=depts[dcode].id,
            assigned_employee_id=emp_id,
            asset_tag=tag,
            serial_number=serial,
            name=name,
            hostname=host,
            category=cat,
            manufacturer=mfg,
            model=model,
            status=status,
            lifecycle_stage="DISPOSED" if status == "RETIRED" else "ACTIVE",
            condition="FAIR" if status == "RETIRED" else "GOOD",
            location="Bengaluru HQ",
            operating_system=os_name,
            cpu=cpu,
            ram_gb=ram,
            storage_gb=sto,
            vendor="Enterprise Direct IT",
            purchase_date=today - timedelta(days=buy_ago),
            purchase_cost=cost,
            warranty_expiry=today + timedelta(days=war_in),
        )
        db.add(a)
        db.flush()
        assets.append(a)
        if emp_id:
            db.add(
                AssetAssignment(
                    organization_id=org.id,
                    asset_id=a.id,
                    employee_id=emp_id,
                    assigned_by_user_id=admin_user.id,
                    assigned_at=now - timedelta(days=max(10, buy_ago - 15)),
                    condition_on_assign="NEW",
                )
            )

    # Asset Maintenance
    db.add_all([
        AssetMaintenance(
            organization_id=org.id,
            asset_id=assets[8].id,
            technician_id=technicians[3].id,
            maintenance_type="REPAIR",
            title="NVMe SSD replacement & thermal repaste",
            description="SMART warning detected during routine hardware audit.",
            status="IN_PROGRESS",
            scheduled_date=today - timedelta(days=1),
            cost=245.0,
            vendor="Lenovo Premier Support",
        ),
        AssetMaintenance(
            organization_id=org.id,
            asset_id=assets[5].id,
            technician_id=technicians[0].id,
            maintenance_type="PREVENTIVE",
            title="Quarterly BIOS & RAID firmware maintenance",
            description="Apply critical security microcode updates in maintenance window.",
            status="SCHEDULED",
            scheduled_date=today + timedelta(days=10),
            cost=0.0,
            vendor="Internal IT Ops",
        ),
    ])

    # Software Inventory & Licenses
    sw_specs = [
        ("Microsoft 365 E3", "Microsoft", "2026.1", "Productivity", "Cross-Platform", 50, 38, "SUBSCRIPTION", "M365-****-****-E3A9", 18000.0, 19),
        ("CrowdStrike Falcon Pro", "CrowdStrike", "7.18", "Security", "Windows", 40, 34, "SUBSCRIPTION", "CSF-****-****-99Q2", 14400.0, 140),
        ("JetBrains All Products", "JetBrains", "2025.3", "Development", "Cross-Platform", 20, 14, "SUBSCRIPTION", "JB-****-****-44K1", 5980.0, 26),
        ("Docker Business", "Docker Inc.", "4.36", "DevOps", "Windows", 25, 18, "SUBSCRIPTION", "DKR-****-****-77M5", 6000.0, 210),
        ("Figma Organization", "Figma", "Web", "Design", "Cross-Platform", 12, 9, "SUBSCRIPTION", "FIG-****-****-22P8", 5400.0, 95),
    ]
    for name, pub, ver, cat, plat, total, used, ltype, masked, cost, exp_in in sw_specs:
        sw = SoftwareProduct(
            organization_id=org.id,
            name=name,
            publisher=pub,
            version_label=ver,
            category=cat,
            platform=plat,
            is_approved=True,
            total_seats=total,
            assigned_seats=used,
        )
        db.add(sw)
        db.flush()
        db.add(
            SoftwareLicense(
                organization_id=org.id,
                software_product_id=sw.id,
                assigned_asset_id=assets[0].id,
                assigned_employee_id=employees[0].id,
                license_type=ltype,
                license_key_masked=masked,
                seats=total,
                cost=cost,
                vendor="Enterprise Software Reseller",
                purchase_date=today - timedelta(days=340),
                expiry_date=today + timedelta(days=exp_in),
                status="ACTIVE",
            )
        )

    # Support Tickets
    ticket_specs = [
        ("OPS-1001", "VPN tunnel drops every 15 minutes on Wi-Fi 6", "Employees connecting from Pune Hub experience periodic WireGuard handshake resets.", "Network", "HIGH", "IN_PROGRESS", employees[4].id, technicians[1].id, assets[1].id, 6, None),
        ("OPS-1002", "Primary backup server disk utilization above 85%", "Alert triggered on SRV-BKP-02 after weekly full snapshot retention job.", "Infrastructure", "CRITICAL", "ASSIGNED", employees[0].id, technicians[0].id, assets[6].id, 2, None),
        ("OPS-1003", "Request Figma Organization seat for onboarding", "New product designer starts next Monday and requires Figma access.", "Software", "LOW", "OPEN", employees[8].id, None, None, 18, None),
        ("OPS-1004", "Outlook MFA prompt loop after password rotation", "Desktop client keeps prompting for modern auth after AD password reset.", "Access", "MEDIUM", "RESOLVED", employees[6].id, technicians[2].id, assets[3].id, 52, "Cleared stale credential vault token and re-registered device MFA."),
        ("OPS-1005", "ThinkStation P360 NVMe SMART failure warning", "Workstation shows critical read error rate during build compile.", "Hardware", "HIGH", "ON_HOLD", employees[11].id, technicians[3].id, assets[8].id, 28, None),
        ("OPS-1006", "GitHub SSO login returns SAML assertion mismatch", "CI/CD group sync affected two newly transferred engineers.", "Access", "HIGH", "IN_PROGRESS", employees[5].id, technicians[2].id, assets[2].id, 9, None),
        ("OPS-1007", "Configure second 4K display dock at desk B-14", "USB-C Thunderbolt dock outputs 30Hz instead of 60Hz.", "Hardware", "LOW", "CLOSED", employees[8].id, technicians[3].id, assets[10].id, 120, "Updated Thunderbolt dock firmware to v4.1 and verified 4K@60Hz."),
        ("OPS-1008", "Request temporary AWS staging read-only role", "Finance automation script needs Cost Explorer read access for Q4 close.", "Security", "MEDIUM", "OPEN", employees[7].id, None, None, 10, None),
        ("OPS-1009", "CrowdStrike sensor update pending reboot", "Three laptops in Sales require maintenance restart banner.", "Security", "MEDIUM", "RESOLVED", employees[9].id, technicians[0].id, assets[4].id, 72, "Scheduled graceful restart window; all 3 endpoints healthy."),
        ("OPS-1010", "Conference room projector HDMI handshake issue", "Room 3A displays intermittent blank screen during Teams calls.", "Hardware", "LOW", "ASSIGNED", employees[10].id, technicians[3].id, None, 15, None),
    ]
    for num, title, desc, cat, prio, status, req_id, tech_id, asset_id, hrs_ago, res_notes in ticket_specs:
        created = now - timedelta(hours=hrs_ago)
        sla = sla_map[prio]
        due = created + timedelta(minutes=sla.resolution_minutes)
        resolved = (now - timedelta(hours=max(1, hrs_ago - 4))) if status in ("RESOLVED", "CLOSED") else None
        closed = (now - timedelta(hours=max(0, hrs_ago - 12))) if status == "CLOSED" else None
        t = Ticket(
            organization_id=org.id,
            ticket_number=num,
            title=title,
            description=desc,
            category=cat,
            priority=prio,
            status=status,
            requester_employee_id=req_id,
            created_by_user_id=admin_user.id,
            assigned_technician_id=tech_id,
            asset_id=asset_id,
            sla_policy_id=sla.id,
            sla_due_at=due,
            first_response_at=created + timedelta(minutes=18) if tech_id else None,
            resolved_at=resolved,
            closed_at=closed,
            sla_breached=(status not in ("RESOLVED", "CLOSED") and due < now),
            resolution_notes=res_notes,
            created_at=created,
            updated_at=now - timedelta(minutes=30),
        )
        db.add(t)
        db.flush()
        db.add(
            TicketStatusHistory(
                organization_id=org.id,
                ticket_id=t.id,
                changed_by_user_id=admin_user.id,
                changed_by_name=admin_user.full_name,
                from_status=None,
                to_status="OPEN",
                note="Ticket created",
                created_at=created,
            )
        )
        if status != "OPEN":
            db.add(
                TicketStatusHistory(
                    organization_id=org.id,
                    ticket_id=t.id,
                    changed_by_user_id=manager_user.id,
                    changed_by_name=manager_user.full_name,
                    from_status="OPEN",
                    to_status=status,
                    note=f"Status updated to {status}",
                    created_at=created + timedelta(hours=1),
                )
            )
        if tech_id:
            db.add(
                TicketAssignment(
                    organization_id=org.id,
                    ticket_id=t.id,
                    technician_id=tech_id,
                    assigned_by_user_id=manager_user.id,
                    assigned_at=created + timedelta(minutes=20),
                )
            )
        if num in ("OPS-1001", "OPS-1002"):
            db.add(
                TicketComment(
                    organization_id=org.id,
                    ticket_id=t.id,
                    author_user_id=tech_user.id,
                    author_name=tech_user.full_name,
                    body="Initial diagnostics complete. Monitoring telemetry and reviewing firewall session logs.",
                    is_internal=True,
                )
            )

    # Device Heartbeats (authorized telemetry snapshots)
    hb_hosts = [
        ("WS-ENG-001", assets[0].id, "Windows 11 Pro", "24H2", 28.4, 54.2, 17.3, 32.0, 42.1, 421.0, 1000.0, 86400),
        ("WS-ENG-002", assets[1].id, "Windows 11 Pro", "24H2", 44.1, 68.5, 21.9, 32.0, 58.3, 583.0, 1000.0, 43200),
        ("SRV-CORE-01", assets[5].id, "Windows Server 2022", "21H2", 36.7, 61.0, 78.1, 128.0, 48.9, 3912.0, 8000.0, 1728000),
        ("SRV-BKP-02", assets[6].id, "Ubuntu 24.04 LTS", "6.8", 62.5, 74.2, 47.5, 64.0, 86.4, 13824.0, 16000.0, 950400),
    ]
    for host, aid, os_n, os_v, cpu, ram, r_u, r_t, disk, d_u, d_t, up in hb_hosts:
        for i in range(6):
            ts = now - timedelta(minutes=i * 15)
            jitter = (i % 3) * 1.7 - 1.5
            db.add(
                DeviceHeartbeat(
                    organization_id=org.id,
                    asset_id=aid,
                    hostname=host,
                    operating_system=os_n,
                    os_version=os_v,
                    agent_version="1.0.0",
                    cpu_percent=round(max(1.0, min(99.0, cpu + jitter)), 1),
                    ram_percent=round(max(5.0, min(99.0, ram + jitter * 0.6)), 1),
                    ram_used_gb=r_u,
                    ram_total_gb=r_t,
                    disk_percent=round(disk, 1),
                    disk_used_gb=d_u,
                    disk_total_gb=d_t,
                    uptime_seconds=up - i * 900,
                    authorized=True,
                    recorded_at=ts,
                )
            )

    # Notifications
    db.add_all([
        Notification(
            organization_id=org.id,
            title="Critical Disk Alert — SRV-BKP-02",
            message="Backup server disk utilization reached 86.4%. Ticket OPS-1002 is assigned.",
            category="MONITORING",
            severity="CRITICAL",
            entity_type="device",
            entity_id=assets[6].id,
            is_read=False,
        ),
        Notification(
            organization_id=org.id,
            title="Warranty Expiring Soon — 2 Assets",
            message="ThinkPad X1 Carbon G11 and ProLiant DL380 warranties expire within 30 days.",
            category="WARRANTY",
            severity="WARNING",
            entity_type="asset",
            entity_id=assets[2].id,
            is_read=False,
        ),
        Notification(
            organization_id=org.id,
            title="License Renewal Reminder",
            message="Microsoft 365 E3 subscription expires in 19 days (38/50 seats active).",
            category="SOFTWARE",
            severity="WARNING",
            entity_type="software",
            is_read=False,
        ),
        Notification(
            organization_id=org.id,
            title="Scheduled Maintenance Upcoming",
            message="Quarterly BIOS & RAID firmware maintenance for SRV-CORE-01 in 10 days.",
            category="MAINTENANCE",
            severity="INFO",
            entity_type="asset",
            entity_id=assets[5].id,
            is_read=True,
            read_at=now - timedelta(hours=3),
        ),
    ])

    # Audit Logs
    db.add_all([
        AuditLog(
            organization_id=org.id,
            actor_user_id=admin_user.id,
            actor_email=admin_user.email,
            action="SYSTEM_INITIALIZED",
            resource_type="organization",
            resource_id=org.id,
            outcome="SUCCESS",
            ip_address="127.0.0.1",
            details_json='{"version":"1.0.0","seeded":true}',
        ),
        AuditLog(
            organization_id=org.id,
            actor_user_id=manager_user.id,
            actor_email=manager_user.email,
            action="TICKET_ASSIGNED",
            resource_type="ticket",
            resource_id="OPS-1002",
            outcome="SUCCESS",
            ip_address="127.0.0.1",
            details_json='{"technician":"Rohan Verma","priority":"CRITICAL"}',
        ),
        AuditLog(
            organization_id=org.id,
            actor_user_id=auditor_user.id,
            actor_email=auditor_user.email,
            action="AUDIT_REVIEW",
            resource_type="audit_log",
            outcome="SUCCESS",
            ip_address="127.0.0.1",
            details_json='{"scope":"quarterly_security_check"}',
        ),
    ])

    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session, include_demo_data=True)
    print("OPSPILOT seed completed successfully.")
