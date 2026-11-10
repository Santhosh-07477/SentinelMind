from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel
from typing import Optional
from app.security.auth import authenticate_user, create_access_token, get_current_user
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])

class LoginRequest(BaseModel):
    username: str
    password: str
    remember_me: Optional[bool] = False

@router.post("/login")
def login(req: LoginRequest):
    user = authenticate_user(req.username, req.password)
    if not user:
        record_audit(
            username=req.username,
            action="LOGIN_FAILED",
            category="AUTH",
            severity="WARNING",
            details=f"Failed login attempt for username '{req.username}'. Invalid credentials.",
            status="FAILED"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid sovereign credentials. Please check your username and password."
        )

    token = create_access_token({"sub": user["username"], "role": user["role"]})
    
    record_audit(
        username=user["username"],
        user_id=user["id"],
        action="LOGIN_SUCCESS",
        category="AUTH",
        severity="INFO",
        details=f"User '{user['username']}' successfully logged in with role '{user['role']}' ({user['department']}).",
        status="SUCCESS"
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
            "department": user["department"],
            "created_at": user["created_at"]
        },
        "sovereignty_status": "LOCAL_SESSION_ESTABLISHED"
    }

@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {
        "user": current_user,
        "permissions": {
            "can_access_admin_panel": current_user["role"] == "admin",
            "can_manage_users": current_user["role"] == "admin",
            "can_upload_documents": current_user["role"] in ["admin", "engineer"],
            "can_run_agents": current_user["role"] in ["admin", "engineer"],
            "can_approve_actions": current_user["role"] in ["admin", "engineer"],
            "can_execute_code": current_user["role"] in ["admin", "engineer"],
            "can_generate_reports": current_user["role"] in ["admin", "engineer"],
            "can_view_audit_logs": current_user["role"] == "admin",
            "can_modify_settings": current_user["role"] == "admin"
        }
    }

@router.get("/demo-credentials")
def get_demo_credentials():
    return [
        {"role": "admin", "username": "admin", "password": "admin123", "name": "Santhosh", "title": "Santhosh (Admin)", "access": "Full Administrative Access"},
        {"role": "engineer", "username": "engineer", "password": "engineer123", "name": "Sahana", "title": "Sahana (Employee / Engineer)", "access": "Document Upload, AI Workbench, Agent Execution & Reports"},
        {"role": "viewer", "username": "viewer", "password": "viewer123", "name": "Jack", "title": "Jack (User / Viewer)", "access": "Read-Only Access"}
    ]
