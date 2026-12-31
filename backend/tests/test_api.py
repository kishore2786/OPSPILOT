"""Comprehensive FastAPI integration & security test suite for OPSPILOT."""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(REPO_ROOT / "database") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "database"))

# Use an isolated temporary SQLite DB for tests
TEST_DB_PATH = BACKEND_DIR / "test_opspilot.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["ENVIRONMENT"] = "development"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-opspilot-pytest-suite-only-0123456789"
os.environ["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "1000"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "1000"

from app.core.config import get_settings

get_settings.cache_clear()

from app.core.database import Base, SessionLocal, engine
from app.main import app
from seed import seed_database


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db, include_demo_data=True)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def _login(client: TestClient, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    data = r.json()
    return {"Authorization": f"Bearer {data['access_token']}", "raw": data}


def test_health_check_and_security_headers(client: TestClient):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"
    assert r.headers.get("X-Content-Type-Options") == "nosniff"
    assert r.headers.get("X-Frame-Options") == "DENY"


def test_auth_login_invalid_and_protected_routes(client: TestClient):
    # Unauthenticated request denied
    r = client.get("/api/v1/dashboard/summary")
    assert r.status_code == 401

    # Invalid password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@opspilot.io", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    # Valid login succeeds
    auth = _login(client, "admin@opspilot.io", "OpsPilot@2026!")
    headers = {"Authorization": auth["Authorization"]}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert "ADMIN" in me.json()["roles"]


def test_rbac_auditor_cannot_mutate_tickets(client: TestClient):
    auth = _login(client, "auditor@opspilot.io", "Auditor@2026!")
    headers = {"Authorization": auth["Authorization"]}
    # Can read tickets
    assert client.get("/api/v1/tickets", headers=headers).status_code == 200
    # Cannot create tickets (missing tickets:write)
    r = client.post(
        "/api/v1/tickets",
        headers=headers,
        json={"title": "Unauthorized", "description": "Should fail RBAC", "priority": "LOW"},
    )
    assert r.status_code == 403


def test_dashboard_live_metrics(client: TestClient):
    auth = _login(client, "admin@opspilot.io", "OpsPilot@2026!")
    headers = {"Authorization": auth["Authorization"]}
    r = client.get("/api/v1/dashboard/summary", headers=headers)
    assert r.status_code == 200
    kpis = r.json()["kpis"]
    assert kpis["total_employees"] >= 10
    assert kpis["total_assets"] >= 10
    assert kpis["total_tickets"] >= 10


def test_employee_crud_and_optimistic_locking(client: TestClient):
    auth = _login(client, "admin@opspilot.io", "OpsPilot@2026!")
    headers = {"Authorization": auth["Authorization"]}

    depts = client.get("/api/v1/departments", headers=headers).json()
    assert len(depts) >= 3

    created = client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "employee_code": "EMP-9901",
            "first_name": "Aarav",
            "last_name": "Nair",
            "email": "aarav.test@opspilot.io",
            "job_title": "QA Engineer",
            "department_id": depts[0]["id"],
            "location": "Bengaluru",
        },
    )
    assert created.status_code == 201, created.text
    emp_id = created.json()["id"]
    ver = created.json()["version"]

    # Update succeeds with matching version
    upd = client.patch(
        f"/api/v1/employees/{emp_id}",
        headers=headers,
        json={"job_title": "Senior QA Engineer", "expected_version": ver},
    )
    assert upd.status_code == 200
    assert upd.json()["version"] == ver + 1

    # Stale version triggers 409 Conflict
    conflict = client.patch(
        f"/api/v1/employees/{emp_id}",
        headers=headers,
        json={"job_title": "Stale Overwrite", "expected_version": ver},
    )
    assert conflict.status_code == 409

    # Soft delete
    dele = client.delete(f"/api/v1/employees/{emp_id}", headers=headers)
    assert dele.status_code == 200


def test_ticket_lifecycle_assignment_comments_and_attachments(client: TestClient):
    auth = _login(client, "admin@opspilot.io", "OpsPilot@2026!")
    headers = {"Authorization": auth["Authorization"]}

    # Create with idempotency key
    idem_headers = {**headers, "X-Idempotency-Key": "test-idem-ticket-001"}
    payload = {
        "title": "Pytest VPN latency check",
        "description": "Investigating intermittent VPN packet loss in branch office.",
        "category": "Network",
        "priority": "HIGH",
    }
    r1 = client.post("/api/v1/tickets", headers=idem_headers, json=payload)
    r2 = client.post("/api/v1/tickets", headers=idem_headers, json=payload)
    assert r1.status_code == 201
    assert r2.json()["id"] == r1.json()["id"]
    tid = r1.json()["id"]

    # Assign technician
    techs = client.get("/api/v1/technicians", headers=headers).json()
    asn = client.post(
        f"/api/v1/tickets/{tid}/assign",
        headers=headers,
        json={"technician_id": techs[0]["id"]},
    )
    assert asn.status_code == 200
    assert asn.json()["status"] == "ASSIGNED"

    # Transition to RESOLVED
    res = client.patch(
        f"/api/v1/tickets/{tid}",
        headers=headers,
        json={"status": "RESOLVED", "resolution_notes": "MTU tuned and verified."},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"

    # Comment
    cmt = client.post(
        f"/api/v1/tickets/{tid}/comments",
        headers=headers,
        json={"body": "Verified stable for 2 hours.", "is_internal": True},
    )
    assert cmt.status_code == 201

    # Reject disallowed executable attachment
    bad_file = client.post(
        f"/api/v1/tickets/{tid}/attachments",
        headers=headers,
        files={"file": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
    )
    assert bad_file.status_code == 400

    # Accept allowed text attachment
    good_file = client.post(
        f"/api/v1/tickets/{tid}/attachments",
        headers=headers,
        files={"file": ("diag.txt", io.BytesIO(b"ping ok 12ms"), "text/plain")},
    )
    assert good_file.status_code == 201


def test_asset_software_monitoring_reports_and_sync(client: TestClient):
    auth = _login(client, "admin@opspilot.io", "OpsPilot@2026!")
    headers = {"Authorization": auth["Authorization"]}

    # Assets
    asset = client.post(
        "/api/v1/assets",
        headers=headers,
        json={
            "asset_tag": "OPS-TST-999",
            "serial_number": "SN-TEST-999",
            "name": "Test Laptop 14",
            "category": "Laptop",
            "ram_gb": 32,
        },
    )
    assert asset.status_code == 201

    # Unauthorized monitoring heartbeat rejected
    unauth_hb = client.post(
        "/api/v1/monitoring/heartbeat",
        headers=headers,
        json={
            "hostname": "UNAUTH-PC",
            "operating_system": "Windows 11",
            "cpu_percent": 15.0,
            "ram_percent": 40.0,
            "disk_percent": 50.0,
            "authorized": False,
        },
    )
    assert unauth_hb.status_code == 403

    # Authorized local metrics snapshot succeeds
    local = client.post("/api/v1/monitoring/collect-local", headers=headers)
    assert local.status_code == 200

    # Exports: CSV, XLSX, PDF
    for fmt, ctype in [
        ("csv", "text/csv"),
        ("xlsx", "spreadsheetml"),
        ("pdf", "application/pdf"),
    ]:
        exp = client.get(f"/api/v1/reports/export/tickets?format={fmt}", headers=headers)
        assert exp.status_code == 200
        assert ctype in exp.headers["content-type"]
        assert len(exp.content) > 100

    # Offline Sync Push with duplicate protection
    sync_payload = {
        "operations": [
            {
                "idempotency_key": "offline-key-abc-001",
                "operation": "CREATE_TICKET",
                "payload": {
                    "title": "Offline Created Request",
                    "description": "Created while temporarily disconnected from server.",
                    "priority": "MEDIUM",
                },
            }
        ]
    }
    s1 = client.post("/api/v1/sync/push", headers=headers, json=sync_payload)
    assert s1.status_code == 200
    assert s1.json()["results"][0]["status"] == "APPLIED"
    s2 = client.post("/api/v1/sync/push", headers=headers, json=sync_payload)
    assert s2.json()["results"][0]["status"] == "DUPLICATE_SKIPPED"

    # Audit logs recorded events
    audits = client.get("/api/v1/audit-logs", headers=headers)
    assert audits.status_code == 200
    assert audits.json()["total"] >= 5


def test_password_reset_flow(client: TestClient):
    forgot = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "manager@opspilot.io"},
    )
    assert forgot.status_code == 200
    detail = forgot.json().get("detail") or ""
    assert detail.startswith("DEV_RESET_TOKEN:")
    tok = detail.replace("DEV_RESET_TOKEN:", "")

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": tok, "new_password": "ManagerNew@2026!"},
    )
    assert reset.status_code == 200

    # New password works, token cannot be reused
    _login(client, "manager@opspilot.io", "ManagerNew@2026!")
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": tok, "new_password": "AnotherNew@2026!"},
    )
    assert reuse.status_code == 400
