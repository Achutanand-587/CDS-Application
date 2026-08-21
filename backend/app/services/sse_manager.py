"""
Emergency Operations Platform — Server-Sent Events (SSE) Bus & Connection Manager
Implements client subscription channels, Last-Event-ID missed-event recovery, and heartbeat keepalives.
"""
import asyncio
import json
import logging
from typing import Dict, Set, Optional, Any
from datetime import datetime, timezone
from app.database import get_db

logger = logging.getLogger("emergency_ops.sse")

class SSEConnectionManager:
    def __init__(self):
        # Maps queue to subscriber context
        self.active_subscribers: Set[asyncio.Queue] = set()

    async def register(self, queue: asyncio.Queue, last_event_id: Optional[str] = None):
        """Registers a new SSE client and streams missed events if Last-Event-ID was passed."""
        self.active_subscribers.add(queue)
        logger.info(f"[SSE] Client connected. Total active connections: {len(self.active_subscribers)}")
        
        # Missed event recovery via outbox
        if last_event_id:
            missed_events = self._fetch_missed_events(last_event_id)
            for event in missed_events:
                await queue.put(event)

    def unregister(self, queue: asyncio.Queue):
        """Removes a disconnected SSE client."""
        if queue in self.active_subscribers:
            self.active_subscribers.remove(queue)
            logger.info(f"[SSE] Client disconnected. Total active connections: {len(self.active_subscribers)}")

    async def broadcast_event(self, event_type: str, data: Dict[str, Any], event_id: Optional[str] = None):
        """Broadcasts an event frame to all connected SSE clients."""
        payload = {
            "id": event_id or f"evt_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
            "event": event_type,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        dead_queues = set()
        for q in list(self.active_subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                dead_queues.add(q)
            except Exception:
                dead_queues.add(q)
                
        for dead_q in dead_queues:
            self.unregister(dead_q)

    def _fetch_missed_events(self, last_event_id: str):
        """Queries the outbox table for events that occurred after the given event ID."""
        events = []
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, event_type, payload, created_at
                    FROM outbox_events
                    WHERE id > ?
                    ORDER BY created_at ASC
                    LIMIT 50
                """, (last_event_id,))
                for row in cursor.fetchall():
                    events.append({
                        "id": row["id"],
                        "event": row["event_type"],
                        "data": json.loads(row["payload"]),
                        "timestamp": row["created_at"]
                    })
        except Exception as e:
            logger.error(f"[SSE] Error fetching missed events: {str(e)}")
        return events

sse_manager = SSEConnectionManager()
