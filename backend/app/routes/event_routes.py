"""
Emergency Operations Platform — Server-Sent Events (SSE) Stream Route
"""
import asyncio
import json
import logging
from typing import Optional
from fastapi import APIRouter, Request, Header
from fastapi.responses import StreamingResponse
from app.services.sse_manager import sse_manager

logger = logging.getLogger("emergency_ops.event_routes")
router = APIRouter(prefix="/api/v1/events", tags=["Real-Time Stream"])

@router.get("/stream")
async def sse_event_stream(
    request: Request,
    last_event_id: Optional[str] = Header(None, alias="Last-Event-ID")
):
    """
    Subscribes to live Server-Sent Events stream.
    Broadcasts real-time incident state changes, acceptances, rejections, patrols, and heartbeats.
    """
    queue = asyncio.Queue(maxsize=100)
    await sse_manager.register(queue, last_event_id=last_event_id)
    
    async def event_generator():
        try:
            # Send initial connection frame
            init_frame = f"event: CONNECTED\ndata: {json.dumps({'message': 'Live SSE Stream Connected', 'status': 'ONLINE'})}\n\n"
            yield init_frame
            
            while True:
                # Check for client disconnect
                if await request.is_disconnected():
                    break
                    
                try:
                    # Wait up to 15 seconds for an event, else send heartbeat
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"id: {event['id']}\nevent: {event['event']}\ndata: {json.dumps(event['data'])}\n\n"
                except asyncio.TimeoutError:
                    # Heartbeat frame
                    yield ": ping\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            sse_manager.unregister(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
