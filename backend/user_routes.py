from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone
from app.security.auth import require_role, get_current_user
from app.core.database import get_db_connection, hash_password
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/users", tags=["User & Role Management"])

class CreateUserRequest(BaseModel):
    username: str
    password: str
    full_name: str
    role: str # 'admin', 'engineer', 'viewer'
    department: str

class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    department: Optional[str] = None
    password: Optional[str] = None

@router.get("/permissions-matrix")
def get_permissions_matrix():
    return {
        "roles": [
            {
                "role": "admin",
                "label": "Admin",
                "badge": "Full Administrative Access",
                "sample_user": "Santhosh",
                "permissions": [
                    "Complete administrative access",
                    "Manage operator accounts & credentials",
                    "Manage local Ollama models",
                    "View and export cybersecurity audit logs",
                    "Approve sensitive DCS tool modulations",
                    "Modify air-gap & system policies"
                ]
            },
            {
                "role": "engineer",
                "label": "Employee / Engineer",
                "badge": "Operations & Author",
                "sample_user": "Sahana",
                "permissions": [
                    "Access AI Workbench with Local Ollama Inference",
                    "Upload and index technical SOPs & P&IDs",
                    "Dispatch autonomous agent workflows",
                    "Execute sandboxed Python/Java routines",
                    "Generate Word, Excel, PPTX engineering reports",
                    "Review and approve unit setpoint advisories"
                ]
            },
            {
                "role": "viewer",
                "label": "User / Viewer",
                "badge": "Read-Only Access",
                "sample_user": "Jack",
                "permissions": [
                    "Read-only access to indexed manuals",
                    "Inspect local inference status",
                    "Preview verified technical reports",
                    "Query RAG knowledge base in read-only mode"
                ]
            }
        ]
    }

@router.get("")
def list_users(current_user: dict = Depends(require_role(["admin"]))):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, username, full_name, role, department, created_at, is_active 
    FROM users 
    ORDER BY id ASC
    """)
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return users

@router.post("")
def create_new_user(req: CreateUserRequest, current_user: dict = Depends(require_role(["admin"]))):
    if req.role not in ["admin", "engineer", "viewer"]:
        raise HTTPException(status_code=400, detail="Invalid role. Must be 'admin', 'engineer', or 'viewer'.")

    conn = get_db_connection()
    cursor = conn.cursor()

    # Check if username exists
    cursor.execute("SELECT id FROM users WHERE username = ?", (req.username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"Username '{req.username}' already exists.")

    now = datetime.now(timezone.utc).isoformat()
    pwd_hash = hash_password(req.password)

    cursor.execute("""
    INSERT INTO users (username, password_hash, full_name, role, department, created_at, is_active)
    VALUES (?, ?, ?, ?, ?, ?, 1)
    """, (req.username, pwd_hash, req.full_name, req.role, req.department, now))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="USER_CREATED",
        category="AUTH",
        severity="WARNING",
        details=f"Admin created new user '{req.username}' with role '{req.role}' in '{req.department}'."
    )

    return {
        "id": new_id,
        "username": req.username,
        "full_name": req.full_name,
        "role": req.role,
        "department": req.department,
        "is_active": 1,
        "created_at": now
    }

@router.put("/{user_id}")
def update_user(user_id: int, req: UpdateUserRequest, current_user: dict = Depends(require_role(["admin"]))):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    target_user = cursor.fetchone()
    if not target_user:
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")

    updates = []
    params = []

    if req.full_name is not None:
        updates.append("full_name = ?")
        params.append(req.full_name)
    if req.role is not None:
        if req.role not in ["admin", "engineer", "viewer"]:
            raise HTTPException(status_code=400, detail="Invalid role")
        updates.append("role = ?")
        params.append(req.role)
    if req.department is not None:
        updates.append("department = ?")
        params.append(req.department)
    if req.password:
        updates.append("password_hash = ?")
        params.append(hash_password(req.password))

    if updates:
        params.append(user_id)
        cursor.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()

    conn.close()

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="USER_UPDATED",
        category="AUTH",
        severity="WARNING",
        details=f"Admin updated profile of user ID {user_id} ({target_user['username']})."
    )

    return {"message": f"User '{target_user['username']}' updated successfully."}

@router.post("/{user_id}/toggle-status")
def toggle_user_status(user_id: int, current_user: dict = Depends(require_role(["admin"]))):
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot toggle status of currently active session account.")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username, is_active FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    if not user:
        conn.close()
        raise HTTPException(status_code=404, detail="User not found")

    new_status = 0 if user["is_active"] else 1
    cursor.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_status, user_id))
    conn.commit()
    conn.close()

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="USER_STATUS_TOGGLED",
        category="AUTH",
        severity="CRITICAL" if new_status == 0 else "WARNING",
        details=f"Admin set status of user '{user['username']}' to {'ACTIVE' if new_status else 'DEACTIVATED'}."
    )

    return {"user_id": user_id, "is_active": new_status, "message": f"User status set to {'Active' if new_status else 'Deactivated'}."}
