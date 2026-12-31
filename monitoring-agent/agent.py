"""
OPSPILOT Authorized Windows Monitoring Agent
============================================
Collects ONLY essential system health metrics:
  - CPU usage (%)
  - RAM usage (%, GB)
  - Disk usage (%, GB)
  - Device hostname
  - Operating system & version
  - System uptime

Strictly NO keylogging, NO password collection, NO webcam/mic capture,
NO screen capture, and NO covert employee surveillance.
Requires explicit --authorize flag and valid bearer token.
"""
from __future__ import annotations

import argparse
import os
import platform
import time
from datetime import datetime, timezone

import httpx
import psutil


def collect_metrics(agent_version: str = "1.0.0") -> dict:
    cpu = round(psutil.cpu_percent(interval=0.5), 1)
    mem = psutil.virtual_memory()
    disk_path = "C:\\" if platform.system() == "Windows" else "/"
    disk = psutil.disk_usage(disk_path)
    uptime = max(0, int(time.time() - psutil.boot_time()))

    return {
        "hostname": platform.node(),
        "operating_system": f"{platform.system()} {platform.release()}",
        "os_version": platform.version(),
        "agent_version": agent_version,
        "cpu_percent": cpu,
        "ram_percent": round(mem.percent, 1),
        "ram_used_gb": round(mem.used / (1024**3), 2),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "disk_percent": round(disk.percent, 1),
        "disk_used_gb": round(disk.used / (1024**3), 2),
        "disk_total_gb": round(disk.total / (1024**3), 2),
        "uptime_seconds": uptime,
        "authorized": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="OPSPILOT Authorized Monitoring Agent")
    parser.add_argument(
        "--url",
        default=os.getenv("MONITORING_API_URL", "http://127.0.0.1:8000/api/v1/monitoring/heartbeat"),
        help="OPSPILOT heartbeat endpoint URL",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("MONITORING_AGENT_TOKEN", ""),
        help="Bearer access token with monitoring:write permission",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.getenv("MONITORING_INTERVAL_SECONDS", "30")),
        help="Polling interval in seconds (minimum 10)",
    )
    parser.add_argument("--once", action="store_true", help="Send a single authorized snapshot and exit")
    parser.add_argument(
        "--authorize",
        action="store_true",
        help="Explicit confirmation that this device owner authorized health monitoring",
    )
    args = parser.parse_args()

    if not args.authorize:
        print(
            "[OPSPILOT Agent] Refusing to start: explicit --authorize confirmation is required.\n"
            "This agent collects ONLY CPU, RAM, Disk, hostname, OS, and uptime."
        )
        return 2

    if not args.token:
        print("[OPSPILOT Agent] Error: --token or MONITORING_AGENT_TOKEN is required.")
        return 2

    interval = max(10, args.interval)
    headers = {"Authorization": f"Bearer {args.token}"}
    print(
        f"[OPSPILOT Agent] Started (authorized). Target={args.url} Interval={interval}s Host={platform.node()}"
    )

    with httpx.Client(timeout=10.0) as client:
        while True:
            payload = collect_metrics()
            try:
                resp = client.post(args.url, json=payload, headers=headers)
                ts = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
                print(
                    f"[{ts}] HTTP {resp.status_code} | CPU {payload['cpu_percent']}% "
                    f"| RAM {payload['ram_percent']}% | Disk {payload['disk_percent']}%"
                )
            except Exception as exc:
                print(f"[OPSPILOT Agent] Failed to send heartbeat: {exc}")

            if args.once:
                break
            time.sleep(interval)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
