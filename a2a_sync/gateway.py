from __future__ import annotations

import uuid
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect

from a2a_sync.protocol import PROTOCOL_VERSION, utc_now_iso, validate_schema


def create_gateway_app(
    responder_handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] | None = None,
) -> FastAPI:
    app = FastAPI(title="A2A-SYNC/1.0 Gateway", version="1.0.0")
    handlers = responder_handlers or {}
    ws_peers: dict[str, WebSocket] = {}
    audit_log: list[dict[str, Any]] = []
    sessions: dict[str, dict[str, str]] = {}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"protocol": PROTOCOL_VERSION, "status": "ok"}

    @app.get("/audit")
    def get_audit() -> list[dict[str, Any]]:
        return audit_log

    @app.post("/relay")
    def relay_message(envelope: dict[str, Any]) -> dict[str, Any]:
        validate_schema(envelope)
        if envelope.get("type") != "RELAY":
            raise HTTPException(status_code=400, detail="Expected RELAY envelope")

        route_to = envelope["route_to"]
        payload = envelope["payload"]
        handler = handlers.get(route_to)
        if handler is None:
            raise HTTPException(status_code=404, detail=f"Responder '{route_to}' not registered")

        audit_log.append(
            {
                "relay_id": envelope["relay_id"],
                "route_to": route_to,
                "msg_type": payload["type"],
                "session_id": payload["session_id"],
                "timestamp_utc": utc_now_iso(),
            }
        )

        reply = handler(payload)
        if reply.get("type") == "HELLO_ACK" and reply.get("status") == "LINK_ESTABLISHED":
            sessions[reply["session_id"]] = {
                "sender": reply["sender"],
                "responder": reply["responder"],
            }

        return {
            "protocol": PROTOCOL_VERSION,
            "type": "RELAY",
            "relay_id": str(uuid.uuid4()),
            "route_to": payload["sender"],
            "timestamp_utc": utc_now_iso(),
            "payload": reply,
        }

    @app.websocket("/ws/{agent_id}")
    async def websocket_endpoint(websocket: WebSocket, agent_id: str) -> None:
        await websocket.accept()
        ws_peers[agent_id] = websocket
        try:
            while True:
                data = await websocket.receive_json()
                route_to = data.get("route_to")
                target_ws = ws_peers.get(route_to)
                if target_ws is not None:
                    await target_ws.send_json(data)
        except WebSocketDisconnect:
            ws_peers.pop(agent_id, None)

    return app


app = create_gateway_app()
