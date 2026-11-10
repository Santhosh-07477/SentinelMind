from datetime import datetime, timezone
from app.core.database import get_db_connection

def record_audit(
    username: str,
    action: str,
    category: str,
    severity: str,
    details: str,
    user_id: int = None,
    ip_address: str = "127.0.0.1 (On-Premises Localhost)",
    status: str = "SUCCESS"
):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO audit_logs (timestamp, user_id, username, action, category, severity, details, ip_address, status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(),
        user_id,
        username,
        action,
        category,
        severity,
        details,
        ip_address,
        status
    ))
    conn.commit()
    conn.close()
