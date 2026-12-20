"""WebSocket Real-Time Synchronization for Live Clinician Queue."""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from apps.api.src.core.security import decode_token

logger = logging.getLogger("triageflow.ws")

router = APIRouter(tags=["WebSocket"])


class ConnectionManager:
    """Manages active WebSocket connections partitioned by hospital tenant."""

    def __init__(self):
        # tenant_id -> list of active WebSockets
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, tenant_id: str):
        await websocket.accept()
        if tenant_id not in self.active_connections:
            self.active_connections[tenant_id] = []
        self.active_connections[tenant_id].append(websocket)
        logger.info("WebSocket connected for tenant %s. Active: %d", tenant_id, len(self.active_connections[tenant_id]))

    def disconnect(self, websocket: WebSocket, tenant_id: str):
        if tenant_id in self.active_connections:
            if websocket in self.active_connections[tenant_id]:
                self.active_connections[tenant_id].remove(websocket)
            if not self.active_connections[tenant_id]:
                del self.active_connections[tenant_id]
        logger.info("WebSocket disconnected for tenant %s.", tenant_id)

    async def broadcast_queue_update(self, tenant_id: str, payload: dict):
        """Broadcast live queue mutation (new patient, acuity change, or disposition)."""
        if tenant_id not in self.active_connections:
            return
        dead_connections = []
        for connection in self.active_connections[tenant_id]:
            try:
                await connection.send_json(payload)
            except Exception:
                dead_connections.append(connection)

        for dead in dead_connections:
            self.disconnect(dead, tenant_id)


manager = ConnectionManager()


@router.websocket("/ws/queue/{tenant_id}")
async def queue_websocket_endpoint(websocket: WebSocket, tenant_id: str):
    """Real-time bidirectional WebSocket stream for clinician priority queue.
    
    Requires ?token=<jwt> query parameter. Rejects invalid tokens and cross-tenant attempts with code 1008.
    """
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="Missing authentication token")
        return

    payload = decode_token(token)
    if not payload or payload.get("tenant_id") != tenant_id:
        await websocket.close(code=1008, reason="Unauthorized or cross-tenant policy violation")
        return

    await manager.connect(websocket, tenant_id)
    try:
        # Send initial confirmation message
        await websocket.send_json({
            "type": "CONNECTED",
            "tenant_id": tenant_id,
            "user_id": payload.get("sub"),
            "message": "Subscribed to live queue updates.",
        })
        while True:
            # Keep connection alive; receive client acknowledgments or heartbeats
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect(websocket, tenant_id)
    except Exception as exc:
        logger.warning("WebSocket exception: %s", exc)
        manager.disconnect(websocket, tenant_id)
