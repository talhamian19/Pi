"""
WebSocket endpoint for real-time data streaming to the frontend.
Streams: live tick prices, new signals, signal status updates.
"""
import asyncio
import json
from datetime import datetime
from typing import Set
from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger

from app.services.market_data.manager import market_data_manager
from app.services.strategy.engine import strategy_engine


class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        logger.info(f"WS client connected. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        logger.info(f"WS client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        if not self.active_connections:
            return
        payload = json.dumps(message, default=str)
        dead = set()
        for connection in self.active_connections.copy():
            try:
                await connection.send_text(payload)
            except Exception:
                dead.add(connection)
        for d in dead:
            self.active_connections.discard(d)


manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send initial state
        tick = await market_data_manager.get_latest_tick()
        if tick:
            await websocket.send_text(json.dumps({
                "type": "tick",
                "data": {"bid": tick.bid, "ask": tick.ask, "mid": tick.mid, "spread": round(tick.spread, 4)},
                "timestamp": datetime.utcnow().isoformat(),
            }))

        # Start streaming
        while True:
            try:
                # Check for client messages (ping/pong, subscription changes)
                try:
                    msg = await asyncio.wait_for(websocket.receive_text(), timeout=1.0)
                    data = json.loads(msg)
                    if data.get("type") == "ping":
                        await websocket.send_text(json.dumps({"type": "pong"}))
                except asyncio.TimeoutError:
                    pass

            except WebSocketDisconnect:
                break

    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)


async def broadcast_tick():
    """Called by background task every 2 seconds."""
    tick = await market_data_manager.get_latest_tick()
    if tick:
        await manager.broadcast({
            "type": "tick",
            "data": {
                "bid": tick.bid,
                "ask": tick.ask,
                "mid": tick.mid,
                "spread": round(tick.spread, 4),
            },
            "timestamp": datetime.utcnow().isoformat(),
        })


async def broadcast_new_signal(signal_data: dict):
    """Called when a new signal is generated."""
    await manager.broadcast({
        "type": "new_signal",
        "data": signal_data,
        "timestamp": datetime.utcnow().isoformat(),
    })


async def broadcast_signal_update(signal_id: str, update: dict):
    """Called when a signal's status changes (TP/SL hit)."""
    await manager.broadcast({
        "type": "signal_update",
        "signal_id": signal_id,
        "data": update,
        "timestamp": datetime.utcnow().isoformat(),
    })
