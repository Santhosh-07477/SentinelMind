from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.security.auth import get_current_user, require_role
from app.agents.orchestrator import (
    AGENT_PROFILES, WORKFLOW_STEPS, create_agent_task, get_task_details, approve_task_step
)
from app.core.database import get_db_connection
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/agents", tags=["Agentic AI Orchestrator"])

class CreateTaskRequest(BaseModel):
    agent_id: str
    task_title: str
    description: str
    priority: Optional[str] = "MEDIUM" # LOW, MEDIUM, HIGH, CRITICAL
    tools: List[str]

class ApprovalDecisionRequest(BaseModel):
    decision: bool # True = Approve, False = Reject
    reason: Optional[str] = None

@router.get("/profiles")
def get_agent_profiles():
    available_tools = [
        {"id": "local_rag_search", "name": "Local RAG Vector Search", "is_sensitive": False, "desc": "Searches on-premise indexed documentation."},
        {"id": "document_text_extractor", "name": "Document Text & Table Extractor", "is_sensitive": False, "desc": "Extracts raw text and table structures."},
        {"id": "standards_cross_reference", "name": "API/OISD Standards Cross-Referencing", "is_sensitive": False, "desc": "Audits parameters against API 570 / OISD-118."},
        {"id": "refinery_telemetry_query", "name": "Historian Telemetry Query", "is_sensitive": False, "desc": "Reads live sensor telemetry buffers."},
        {"id": "python_sandbox_runner", "name": "Restricted Python AST Sandbox", "is_sensitive": False, "desc": "Executes isolated calculations."},
        {"id": "report_compiler", "name": "Report Synthesizer (Docx/Xlsx/Pptx)", "is_sensitive": False, "desc": "Compiles structured engineering reports."},
        {"id": "dcs_parameter_advisory", "name": "DCS Setpoint Advisory Bus", "is_sensitive": True, "desc": "REQUIRES HUMAN APPROVAL: Proposes valve setpoint changes."},
        {"id": "system_config_writer", "name": "System Config Writer", "is_sensitive": True, "desc": "REQUIRES HUMAN APPROVAL: Modifies internal unit limits."}
    ]
    return {
        "agents": AGENT_PROFILES,
        "workflow_steps": WORKFLOW_STEPS,
        "tools": available_tools
    }

@router.get("/tasks")
def list_agent_tasks(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, agent_name, task_title, description, priority, status, current_step, approval_status, created_by, created_at, updated_at 
    FROM agent_tasks 
    ORDER BY created_at DESC
    """)
    tasks = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return tasks

@router.get("/tasks/{task_id}")
def get_task(task_id: str, current_user: dict = Depends(get_current_user)):
    task = get_task_details(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Agent task not found")
    return task

@router.post("/tasks")
def dispatch_task(req: CreateTaskRequest, current_user: dict = Depends(require_role(["admin", "engineer"]))):
    task = create_agent_task(
        agent_id=req.agent_id,
        task_title=req.task_title,
        description=req.description,
        priority=req.priority or "MEDIUM",
        selected_tools=req.tools,
        username=current_user["username"]
    )

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="AGENT_TASK_CREATED",
        category="AGENT",
        severity="INFO" if req.priority != "CRITICAL" else "WARNING",
        details=f"Dispatched task '{req.task_title}' to agent '{task['agent_name']}' [Priority: {req.priority}]."
    )

    return task

@router.post("/tasks/{task_id}/decision")
@router.post("/{task_id}/approve")
@router.post("/tasks/{task_id}/approve")
def review_task_action(
    task_id: str,
    req: Optional[ApprovalDecisionRequest] = None,
    current_user: dict = Depends(require_role(["admin", "engineer"]))
):
    task = get_task_details(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Agent task not found")

    decision = True if req is None else req.decision
    if task["status"] != "WAITING_FOR_APPROVAL":
        raise HTTPException(status_code=400, detail=f"Task is currently in '{task['status']}' state, not awaiting approval.")

    updated_task = approve_task_step(task_id, approved_by=current_user["username"], decision=decision)

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="APPROVAL_DECISION",
        category="APPROVAL",
        severity="WARNING" if req.decision else "INFO",
        details=f"Human operator {current_user['username']} {'APPROVED' if req.decision else 'REJECTED'} action on task {task_id}."
    )

    return updated_task
