"""
Emergency Operations Platform — Append-Only Operational Audit Service
"""
import uuid
import json
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from app.database import get_db

logger = logging.getLogger("emergency_ops.audit")

def log_audit_event(
    action: str,
    entity: str,
    entity_id: str,
    actor_email: str,
    actor_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    conn = None
):
    """Writes an immutable record to operational_audit_logs."""
    event_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    cid = correlation_id or f"EVT-{datetime.now().year}-{uuid.uuid4().hex[:8].upper()}"
    meta_json = json.dumps(metadata or {})
    
    try:
        if conn is not None:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO operational_audit_logs (
                    id, actor_id, actor_email, action, entity, entity_id, correlation_id, metadata, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (event_id, actor_id, actor_email, action, entity, entity_id, cid, meta_json, now_iso))
        else:
            with get_db() as db_conn:
                cursor = db_conn.cursor()
                cursor.execute("""
                    INSERT INTO operational_audit_logs (
                        id, actor_id, actor_email, action, entity, entity_id, correlation_id, metadata, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (event_id, actor_id, actor_email, action, entity, entity_id, cid, meta_json, now_iso))
                
        logger.info(f"[AUDIT] action={action} entity={entity}:{entity_id} actor={actor_email} correlationId={cid}")
    except Exception as e:
        logger.error(f"[AUDIT_ERROR] Failed to persist audit log: {str(e)}")
