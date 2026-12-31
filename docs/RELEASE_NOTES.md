# OPSPILOT v1.0.0 — Release Notes

**Release Date:** 2026-12-31
**Author:** KISHORE M.
**Tagline:** One Platform. Complete IT Control.

## Highlights

- Complete enterprise IT Operations & Asset Management backend built on FastAPI, SQLAlchemy 2.0, Alembic, and Pydantic v2 with PostgreSQL & SQLite support.
- 26 normalized database tables with tenant isolation, foreign keys, indexes, soft deletes, and optimistic concurrency versions.
- Premium dark/light desktop workspace built with React 18, TypeScript, Vite, Tailwind CSS v4, TanStack Query, Zustand, Lucide icons, and Recharts.
- Tauri 2 desktop shell configuration with least-privilege capabilities and CSP headers.
- Transparent, opt-in Windows health monitoring agent (CPU/RAM/Disk/OS/uptime only).
- Real CSV, Excel (`.xlsx`), and PDF (`.pdf`) report exports.
- Offline-first read cache, idempotent mutation queue, and conflict detection engine.
- Docker Compose production stack and GitHub Actions CI pipeline.

## Pre-Production Security Checklist

- [ ] Copy `.env.example` to `.env` and generate a cryptographically random `JWT_SECRET_KEY`.
- [ ] Set `ENVIRONMENT=production`, `DEBUG=false`, and `SEED_DEMO_DATA=false`.
- [ ] Rotate all demo account passwords immediately.
- [ ] Point `DATABASE_URL` to a managed PostgreSQL instance with TLS and automated `pg_dump` backups.
- [ ] Configure `CORS_ORIGINS` strictly for your production desktop origin.
- [ ] Serve backend behind HTTPS/TLS reverse proxy.
