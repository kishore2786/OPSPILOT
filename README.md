# OPSPILOT

**Intelligent IT Operations & Asset Management Platform**
*One Platform. Complete IT Control.*

Developed by **KISHORE M.** | Target OS: Windows 11 (Windows 10 compatible)

---

## Key Capabilities

- **Authentication & RBAC** — Argon2id password hashing, JWT access/refresh token rotation, single-use password reset tokens, account lockout after 5 failed attempts, 5 built-in roles (`ADMIN`, `IT_MANAGER`, `TECHNICIAN`, `EMPLOYEE`, `AUDITOR`), and fine-grained permission enforcement.
- **Operations Overview Dashboard** — Live SQL-backed KPIs, 7-day ticket trend charts, asset status distribution, technician workload bars, SLA breach counts, warranty/license expiry alerts, and recent audit activity.
- **Ticket Management** — Full lifecycle (`OPEN`, `ASSIGNED`, `IN_PROGRESS`, `ON_HOLD`, `RESOLVED`, `CLOSED`), SLA policies & breach detection, technician assignments, internal/public comments, validated file attachments (extension whitelist, size cap, SHA-256 hash, path-traversal defense), status timeline, and optimistic concurrency control.
- **Employees & Departments** — Full directory CRUD, departmental cost centers, search/filtering/pagination, employee profiles with assigned assets and ticket history, soft deletion.
- **Hardware Asset Management** — Device registry, serial number & tag uniqueness, hardware specs, purchase/warranty tracking, assignment/return history, lifecycle stages, and maintenance scheduling.
- **Technician Management** — Support tiers (`L1`–`LEAD`), skill matrices, live workload capacity utilization, availability toggles, and MTTR metrics.
- **Software Inventory & Licenses** — Product catalog, masked license keys, seat utilization, and 30-day renewal alerts.
- **Authorized System Monitoring** — Transparent, opt-in endpoint health telemetry (`CPU %`, `RAM %`, `Disk %`, hostname, OS version, uptime only). **No keylogging, password capture, webcam/mic capture, screen recording, or covert surveillance.**
- **Notifications & WebSockets** — Real-time organization-scoped event broadcasts (`/ws/events`), unread indicator drawer, and warranty/license reminder scanner.
- **Reports & Exports** — Live CSV, styled Excel (`.xlsx` via OpenPyXL), and landscape PDF (`.pdf` via ReportLab) exports for tickets, employees, assets, and technician performance.
- **Offline-First Cache & Sync** — Local read caching, offline mutation queue with UUID idempotency keys, automatic replay on reconnection, and `409 Conflict` detection preventing silent overwrites.
- **Audit Logs & Settings** — Immutable security/business audit trail, company profile, dark/light theme switcher, password change, role matrix, and local SQLite backup creation.

---

## Quick Start (Windows PowerShell)

### One-Command Dev Launcher
```powershell
powershell -ExecutionPolicy Bypass -File C:\OPSPILOT\scripts\start-dev.ps1
```

### Manual Backend Setup
```powershell
cd C:\OPSPILOT\backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe ..\database\seed.py
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs (development mode): `http://127.0.0.1:8000/api/docs`

### Manual Desktop UI Setup
```powershell
cd C:\OPSPILOT\desktop
npm install
npm run dev
```
Open: `http://localhost:5173`

### Authorized Monitoring Agent (Opt-In)
```powershell
C:\OPSPILOT\backend\.venv\Scripts\python.exe C:\OPSPILOT\monitoring-agent\agent.py `
  --authorize `
  --token "<YOUR_ACCESS_TOKEN>" `
  --once
```

---

## Development Demo Accounts

> **WARNING:** These credentials are for local development & demonstration only. Change all passwords and set a strong `JWT_SECRET_KEY` before production deployment.

| Role | Email | Password |
| :--- | :--- | :--- |
| Administrator | `admin@opspilot.io` | `OpsPilot@2026!` |
| IT Manager | `manager@opspilot.io` | `Manager@2026!` |
| Technician | `tech@opspilot.io` | `TechUser@2026!` |
| Auditor (Read-Only) | `auditor@opspilot.io` | `Auditor@2026!` |

---

## Architecture Overview

```mermaid
flowchart LR
  UI["OPSPILOT Desktop (React + TS + Vite / Tauri 2)"] -->|"REST + JWT + Idempotency"| API["FastAPI Backend"]
  UI <-->|"WebSocket /ws/events"| WS["Org Event Hub"]
  UI --- CACHE["Offline Cache & Sync Queue"]
  AGENT["Opt-In Monitoring Agent"] -->|"Authorized Heartbeat"| API
  API --> ORM["SQLAlchemy 2.0 + Alembic"]
  ORM --> DB[("SQLite (Dev) / PostgreSQL (Prod)")]
  API --> REDIS[("Redis (Optional Rate-Limit)")]
```

---

## Testing & Verification

```powershell
# Backend integration & security tests
cd C:\OPSPILOT\backend
.\.venv\Scripts\pytest.exe -v

# Frontend type-check, tests & production build
cd C:\OPSPILOT\desktop
npx tsc --noEmit
npx vitest run --environment jsdom
npm run build
```

---

## Docker Production Deployment

```powershell
copy .env.example .env
# Edit .env with strong JWT_SECRET_KEY and POSTGRES_PASSWORD
docker compose up -d --build
```
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/BUILD_STATUS.md](docs/BUILD_STATUS.md) for detailed technical status and packaging steps.

## License

MIT License — Copyright (c) 2026 KISHORE M.
