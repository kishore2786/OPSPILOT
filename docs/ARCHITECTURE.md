# OPSPILOT Architecture & Database Design

## 1. High-Level System Architecture

```mermaid
flowchart TB
  subgraph Client["Windows Desktop Client (desktop/)"]
    REACT["React 18 + TypeScript + Tailwind v4"]
    RQ["TanStack Query + Zustand"]
    SYNC["Offline Cache & Sync Queue"]
    TAURI["Tauri 2 Rust Shell (src-tauri/)"]
    REACT --> RQ --> SYNC
    TAURI --> REACT
  end

  subgraph Server["FastAPI Backend (backend/)"]
    MW["Security Headers + CORS + Rate Limiter"]
    AUTH["Auth & RBAC (Argon2id + PyJWT)"]
    ROUTERS["REST API v1 Routers (12 modules)"]
    WSM["WebSocket Connection Manager"]
    MW --> AUTH --> ROUTERS
    ROUTERS --> WSM
  end

  subgraph Data["Persistence & Services"]
    SQL["PostgreSQL 16 (Prod) / SQLite WAL (Dev)"]
    REDIS["Redis 7 (Optional Rate Limiter)"]
    FS["Validated Uploads & Backups"]
  end

  AGENT["Authorized Monitoring Agent (monitoring-agent/)"] -->|"CPU/RAM/Disk/OS"| MW
  SYNC -->|"HTTPS/REST + X-Idempotency-Key"| MW
  REACT <-->|"WS /ws/events"| WSM
  ROUTERS --> SQL
  MW -.-> REDIS
  ROUTERS --> FS
```

## 2. Entity-Relationship Overview

```mermaid
erDiagram
  ORGANIZATIONS ||--o{ USERS : owns
  ORGANIZATIONS ||--o{ ROLES : defines
  ROLES ||--o{ ROLE_PERMISSIONS : grants
  PERMISSIONS ||--o{ ROLE_PERMISSIONS : mapped
  USERS ||--o{ USER_ROLES : assigned
  ROLES ||--o{ USER_ROLES : includes

  ORGANIZATIONS ||--o{ DEPARTMENTS : contains
  DEPARTMENTS ||--o{ EMPLOYEES : employs
  ORGANIZATIONS ||--o{ TECHNICIANS : staffs

  EMPLOYEES ||--o{ ASSETS : assigned
  ASSETS ||--o{ ASSET_ASSIGNMENTS : history
  ASSETS ||--o{ ASSET_MAINTENANCE : serviced

  SOFTWARE_PRODUCTS ||--o{ SOFTWARE_LICENSES : licensed
  ASSETS ||--o{ SOFTWARE_LICENSES : installed_on

  SLA_POLICIES ||--o{ TICKETS : governs
  EMPLOYEES ||--o{ TICKETS : requests
  TECHNICIANS ||--o{ TICKETS : resolves
  ASSETS ||--o{ TICKETS : relates_to
  TICKETS ||--o{ TICKET_COMMENTS : discusses
  TICKETS ||--o{ TICKET_ATTACHMENTS : attaches
  TICKETS ||--o{ TICKET_ASSIGNMENTS : tracks
  TICKETS ||--o{ TICKET_STATUS_HISTORY : logs

  ASSETS ||--o{ DEVICE_HEARTBEATS : reports
  ORGANIZATIONS ||--o{ NOTIFICATIONS : alerts
  ORGANIZATIONS ||--o{ AUDIT_LOGS : records
  ORGANIZATIONS ||--o{ SYNC_IDEMPOTENCY_KEYS : deduplicates
```

## 3. Offline Synchronization Strategy

1. **Read Cache**: All GET endpoints used by Overview, Tickets, Employees, Assets, Technicians, Software, Monitoring, Reports, Notifications, and Audit Logs write snapshots into local persistent storage keyed by module. When the network drops, `apiRequest()` seamlessly serves cached records and switches the header indicator to `Offline Cache`.
2. **Mutation Queue**: Offline write operations (e.g., ticket creation) are queued with a client-generated UUID `idempotency_key` and optional `expected_version`.
3. **Replay & Deduplication**: When connectivity resumes (or the user triggers **Sync Now**), the client posts queued items to `POST /api/v1/sync/push`. The server checks `sync_idempotency_keys` to guarantee at-most-once execution (`APPLIED` vs `DUPLICATE_SKIPPED`).
4. **Conflict Detection**: Mutable entities carry an incrementing integer `version` column. If a queued update specifies an `expected_version` older than the server's current `version`, the API refuses to overwrite and returns `CONFLICT` so the user can inspect and resolve explicitly.

## 4. Security Controls

- **Password Storage**: Argon2id (`time_cost=2`, `memory_cost=65536`, `parallelism=2`).
- **Session Management**: Short-lived JWT access tokens (30m) + rotating database-backed refresh tokens (7d) with `token_version` revocation on password reset/change.
- **Brute-Force Protection**: Per-IP sliding-window rate limits + automatic 15-minute account lockout after 5 consecutive failed logins.
- **Data Isolation**: Every query scopes rows by `current_user.organization_id`.
- **Upload Safety**: Allowed extension whitelist, 10 MB size cap, randomized server filenames, resolved-path traversal guard, and SHA-256 content hashing.
- **HTTP Hardening**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, strict CORS allowlist, and `no-store` on auth responses.
- **Privacy Guarantee**: Monitoring agent requires explicit `--authorize` flag and collects only host health telemetry.
