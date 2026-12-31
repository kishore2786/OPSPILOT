"""OPSPILOT FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import jwt
from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import (
    assets,
    audit_settings,
    auth,
    dashboard,
    employees,
    monitoring,
    notifications,
    reports,
    software,
    sync,
    technicians,
    tickets,
)
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.rate_limit import rate_limiter
from app.core.security import decode_token
import app.models  # noqa: F401
from app.websocket.manager import ws_manager

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("opspilot")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.seed_demo_data and not settings.is_production:
        try:
            import sys
            from pathlib import Path

            db_dir = Path(__file__).resolve().parents[2] / "database"
            if str(db_dir) not in sys.path:
                sys.path.insert(0, str(db_dir))
            from seed import seed_database  # type: ignore

            with SessionLocal() as session:
                seed_database(session, include_demo_data=True)
            logger.info("Development demo seed verified.")
        except Exception as exc:
            logger.warning("Auto-seed skipped: %s", exc)
    yield


app = FastAPI(
    title="OPSPILOT API",
    description="Intelligent IT Operations & Asset Management Platform — One Platform. Complete IT Control.",
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url="/api/redoc" if not settings.is_production else None,
    openapi_url="/api/openapi.json" if not settings.is_production else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Idempotency-Key"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    if request.url.path.startswith("/api/v1/") and request.url.path != "/api/v1/health":
        allowed, retry = rate_limiter.allow(
            f"api:{client_ip}", settings.rate_limit_requests_per_minute, 60
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please slow down."},
                headers={"Retry-After": str(retry)},
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/v1/auth") else response.headers.get("Cache-Control", "no-cache")
    return response


@app.exception_handler(Exception)
async def safe_global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled server exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": str(exc) if settings.debug and not settings.is_production else "An internal server error occurred."
        },
    )


# Register API v1 routers
API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(employees.router, prefix=API_PREFIX)
app.include_router(technicians.router, prefix=API_PREFIX)
app.include_router(tickets.router, prefix=API_PREFIX)
app.include_router(assets.router, prefix=API_PREFIX)
app.include_router(software.router, prefix=API_PREFIX)
app.include_router(monitoring.router, prefix=API_PREFIX)
app.include_router(notifications.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
app.include_router(audit_settings.router, prefix=API_PREFIX)
app.include_router(sync.router, prefix=API_PREFIX)


@app.get(f"{API_PREFIX}/health", tags=["Health"])
def health_check():
    db_ok = False
    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": "connected" if db_ok else "error",
        "websocket_clients": ws_manager.active_count(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket, token: str = Query(default="")):
    if not token:
        await websocket.close(code=4401)
        return
    try:
        payload = decode_token(token, expected_type="access")
        org_id = payload["org"]
    except jwt.InvalidTokenError:
        await websocket.close(code=4401)
        return

    await ws_manager.connect(org_id, websocket)
    try:
        await websocket.send_json(
            {"event": "connected", "data": {"status": "subscribed", "org_id": org_id}}
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        await ws_manager.disconnect(org_id, websocket)
    except Exception:
        await ws_manager.disconnect(org_id, websocket)
