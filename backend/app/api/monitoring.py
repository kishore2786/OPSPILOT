"""Authorized system health monitoring API (CPU, RAM, Disk, OS, uptime only)."""
from __future__ import annotations

import platform
import time
from datetime import datetime, timezone

import psutil
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_permission
from app.core.database import get_db
from app.models.assets import Asset
from app.models.operations import DeviceHeartbeat
from app.schemas.all import DeviceHealthOut, HeartbeatIn
from app.services.notifications import create_notification
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/monitoring", tags=["System Monitoring"])


def _compute_status(cpu: float, ram: float, disk: float, last_ts: datetime) -> str:
    now = datetime.now(timezone.utc)
    ts = last_ts if last_ts.tzinfo else last_ts.replace(tzinfo=timezone.utc)
    if (now - ts).total_seconds() > 3600 * 6:
        return "STALE"
    if cpu >= 90 or ram >= 90 or disk >= 90:
        return "CRITICAL"
    if cpu >= 75 or ram >= 80 or disk >= 80:
        return "WARNING"
    return "HEALTHY"


@router.get("/devices", response_model=list[DeviceHealthOut])
def list_monitored_devices(
    current_user: CurrentUser = Depends(require_permission("monitoring:read")),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    hosts = db.execute(
        select(DeviceHeartbeat.hostname)
        .where(DeviceHeartbeat.organization_id == org_id)
        .distinct()
        .order_by(DeviceHeartbeat.hostname.asc())
    ).scalars().all()

    results: list[DeviceHealthOut] = []
    for host in hosts:
        samples = db.execute(
            select(DeviceHeartbeat)
            .where(
                DeviceHeartbeat.organization_id == org_id,
                DeviceHeartbeat.hostname == host,
            )
            .order_by(DeviceHeartbeat.recorded_at.desc())
            .limit(12)
        ).scalars().all()
        if not samples:
            continue
        latest = samples[0]
        asset_tag = None
        if latest.asset_id:
            asset = db.get(Asset, latest.asset_id)
            asset_tag = asset.asset_tag if asset else None

        history = [
            {
                "timestamp": s.recorded_at.isoformat(),
                "cpu": s.cpu_percent,
                "ram": s.ram_percent,
                "disk": s.disk_percent,
            }
            for s in reversed(samples)
        ]
        results.append(
            DeviceHealthOut(
                hostname=latest.hostname,
                asset_id=latest.asset_id,
                asset_tag=asset_tag,
                operating_system=latest.operating_system,
                os_version=latest.os_version,
                agent_version=latest.agent_version,
                cpu_percent=latest.cpu_percent,
                ram_percent=latest.ram_percent,
                ram_used_gb=latest.ram_used_gb,
                ram_total_gb=latest.ram_total_gb,
                disk_percent=latest.disk_percent,
                disk_used_gb=latest.disk_used_gb,
                disk_total_gb=latest.disk_total_gb,
                uptime_seconds=latest.uptime_seconds,
                status=_compute_status(
                    latest.cpu_percent,
                    latest.ram_percent,
                    latest.disk_percent,
                    latest.recorded_at,
                ),
                last_heartbeat=latest.recorded_at,
                history=history,
            )
        )
    return results


@router.post("/heartbeat")
def ingest_heartbeat(
    payload: HeartbeatIn,
    current_user: CurrentUser = Depends(require_permission("monitoring:write")),
    db: Session = Depends(get_db),
):
    if not payload.authorized:
        raise HTTPException(
            status_code=403,
            detail="Explicit monitoring authorization is required before submitting device telemetry.",
        )

    asset_id = payload.asset_id
    if not asset_id:
        matched = db.execute(
            select(Asset).where(
                Asset.organization_id == current_user.organization_id,
                Asset.hostname == payload.hostname,
                Asset.is_deleted.is_(False),
            )
        ).scalar_one_or_none()
        asset_id = matched.id if matched else None

    now = datetime.now(timezone.utc)
    hb = DeviceHeartbeat(
        organization_id=current_user.organization_id,
        asset_id=asset_id,
        hostname=payload.hostname.strip(),
        operating_system=payload.operating_system.strip(),
        os_version=payload.os_version,
        agent_version=payload.agent_version,
        cpu_percent=payload.cpu_percent,
        ram_percent=payload.ram_percent,
        ram_used_gb=payload.ram_used_gb,
        ram_total_gb=payload.ram_total_gb,
        disk_percent=payload.disk_percent,
        disk_used_gb=payload.disk_used_gb,
        disk_total_gb=payload.disk_total_gb,
        uptime_seconds=payload.uptime_seconds,
        authorized=True,
        recorded_at=now,
    )
    db.add(hb)

    if payload.cpu_percent >= 90 or payload.ram_percent >= 90 or payload.disk_percent >= 90:
        create_notification(
            db,
            organization_id=current_user.organization_id,
            title=f"High Resource Usage — {payload.hostname}",
            message=f"CPU {payload.cpu_percent:.1f}% | RAM {payload.ram_percent:.1f}% | Disk {payload.disk_percent:.1f}%",
            category="MONITORING",
            severity="CRITICAL",
            entity_type="device",
            entity_id=asset_id,
        )

    db.commit()
    ws_manager.broadcast_sync(
        current_user.organization_id,
        "monitoring.heartbeat",
        {
            "hostname": hb.hostname,
            "cpu_percent": hb.cpu_percent,
            "ram_percent": hb.ram_percent,
            "disk_percent": hb.disk_percent,
            "recorded_at": now.isoformat(),
        },
    )
    return {"status": "accepted", "id": hb.id, "recorded_at": now.isoformat()}


@router.post("/collect-local")
def collect_local_host_metrics(
    current_user: CurrentUser = Depends(require_permission("monitoring:write")),
    db: Session = Depends(get_db),
):
    """Explicitly triggered one-shot health snapshot of the local host (CPU/RAM/Disk/OS only)."""
    cpu = round(psutil.cpu_percent(interval=0.2), 1)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    boot = psutil.boot_time()
    uptime = max(0, int(time.time() - boot))

    payload = HeartbeatIn(
        hostname=platform.node(),
        operating_system=f"{platform.system()} {platform.release()}",
        os_version=platform.version(),
        agent_version="1.0.0-local",
        cpu_percent=cpu,
        ram_percent=round(mem.percent, 1),
        ram_used_gb=round(mem.used / (1024**3), 2),
        ram_total_gb=round(mem.total / (1024**3), 2),
        disk_percent=round(disk.percent, 1),
        disk_used_gb=round(disk.used / (1024**3), 2),
        disk_total_gb=round(disk.total / (1024**3), 2),
        uptime_seconds=uptime,
        authorized=True,
    )
    return ingest_heartbeat(payload, current_user, db)
