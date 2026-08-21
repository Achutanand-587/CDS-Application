"""
Emergency Operations Platform — Transactional Outbox Worker
Polls unprocessed outbox records, broadcasts real-time SSE frames, and marks events as published.
"""
import asyncio
import json
import os
import logging
from datetime import datetime, timezone
from app.database import get_db
from app.services.sse_manager import sse_manager

logger = logging.getLogger("emergency_ops.outbox_worker")

async def run_outbox_processor():
    """Background async worker that processes outbox_events and pushes to SSE clients."""
    if os.environ.get("PYTEST_RUNNING") == "1":
        logger.info("[OUTBOX_WORKER] In-memory test mode active. Skipping continuous background loop.")
        return
        
    logger.info("[OUTBOX_WORKER] Started transactional outbox publisher loop.")
    try:
        while True:
            try:
                unprocessed_events = []
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        SELECT id, event_type, aggregate_type, aggregate_id, correlation_id, payload, created_at
                        FROM outbox_events
                        WHERE published_at IS NULL
                        ORDER BY created_at ASC
                        LIMIT 20
                    """)
                    for row in cursor.fetchall():
                        unprocessed_events.append({
                            "id": row["id"],
                            "eventType": row["event_type"],
                            "payload": json.loads(row["payload"]),
                            "correlationId": row["correlation_id"]
                        })
                    
                    # Mark as published
                    for evt in unprocessed_events:
                        now_iso = datetime.now(timezone.utc).isoformat()
                        cursor.execute("""
                            UPDATE outbox_events
                            SET published_at = ?
                            WHERE id = ?
                        """, (now_iso, evt["id"]))

                # Broadcast outside DB lock
                for evt in unprocessed_events:
                    await sse_manager.broadcast_event(
                        event_type=evt["eventType"],
                        data=evt["payload"],
                        event_id=evt["id"]
                    )

            except Exception as e:
                logger.error(f"[OUTBOX_WORKER] Error in outbox processing cycle: {str(e)}")
                
            await asyncio.sleep(0.5)
    except asyncio.CancelledError:
        logger.info("[OUTBOX_WORKER] Outbox publisher task cancelled.")
