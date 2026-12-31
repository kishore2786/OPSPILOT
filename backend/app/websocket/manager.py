"""WebSocket connection manager for real-time dashboard & notification updates."""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Set

from fastapi import WebSocket


class ConnectionManager:
    """Manages active WebSocket connections scoped by organization_id."""

    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, org_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[org_id].add(websocket)

    async def disconnect(self, org_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._connections.get(org_id)
            if sockets and websocket in sockets:
                sockets.remove(websocket)
            if sockets is not None and len(sockets) == 0:
                self._connections.pop(org_id, None)

    async def broadcast_org(self, org_id: str, event_type: str, payload: dict[str, Any]) -> None:
        message = json.dumps(
            {
                "event": event_type,
                "data": payload,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            default=str,
        )
        async with self._lock:
            targets = list(self._connections.get(org_id, set()))
        dead: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections.get(org_id, set()).discard(ws)

    def broadcast_sync(self, org_id: str, event_type: str, payload: dict[str, Any]) -> None:
        """Fire-and-forget helper callable from synchronous endpoints."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast_org(org_id, event_type, payload))
        except RuntimeError:
            pass

    def active_count(self, org_id: str | None = None) -> int:
        if org_id:
            return len(self._connections.get(org_id, set()))
        return sum(len(s) for s in self._connections.values())


ws_manager = ConnectionManager()
