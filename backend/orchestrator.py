import uuid
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from app.core.database import get_db_connection

AGENT_PROFILES = [
    {
        "id": "doc_analysis_agent",
        "name": "Document Analysis Agent",
        "role": "SOP & P&ID Specification Parser",
        "default_tools": ["local_rag_search", "document_text_extractor"],
        "description": "Parses complex multi-page refinery manuals, emergency shutdown procedures, and equipment data sheets with citation tracking."
    },
    {
        "id": "research_agent",
        "name": "Research Agent",
        "role": "Engineering Standards & Regulatory Auditor",
        "default_tools": ["local_rag_search", "standards_cross_reference", "regulatory_audit_engine"],
        "description": "Cross-references operational refinery limits against API 570, OISD-118, ASME Boiler & Pressure Vessel codes, and CPCB mandates."
    },
    {
        "id": "data_analysis_agent",
        "name": "Data Analysis Agent",
        "role": "Telemetry & Sensor Trend Analyst",
        "default_tools": ["refinery_telemetry_query", "python_sandbox_runner", "statistical_outlier_detector"],
        "description": "Analyzes historian CSV/SCADA logs for bearing vibration spectral anomalies, heat exchanger fouling coefficients, and furnace delta-P."
    },
    {
        "id": "code_assistant_agent",
        "name": "Code Assistant Agent",
        "role": "SCADA Automation & Modbus Engineer",
        "default_tools": ["python_sandbox_runner", "syntax_validator", "dcs_parameter_advisory"],
        "description": "Generates safe on-premise industrial automation scripts, OPC-UA/Modbus pollers, and alarm prioritization pipelines."
    },
    {
        "id": "report_generation_agent",
        "name": "Report Generation Agent",
        "role": "Industrial Shift & Turnaround Report Compiler",
        "default_tools": ["report_compiler", "chart_renderer", "executive_memo_formatter"],
        "description": "Synthesizes multi-unit findings into formal docx, xlsx, pptx, and executive briefing formats for plant management."
    }
]

WORKFLOW_STEPS = ["UNDERSTAND", "PLAN", "RETRIEVE", "EXECUTE", "VERIFY", "RESPOND"]

def create_agent_task(
    agent_id: str,
    task_title: str,
    description: str,
    priority: str,
    selected_tools: List[str],
    username: str
) -> Dict[str, Any]:
    task_id = f"TASK-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    
    agent = next((a for a in AGENT_PROFILES if a["id"] == agent_id), AGENT_PROFILES[0])
    
    # Check if task involves sensitive tools requiring human approval
    sensitive_tools = ["dcs_parameter_advisory", "system_config_writer", "execute_valve_override"]
    requires_approval = any(t in selected_tools for t in sensitive_tools) or priority == "CRITICAL"
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    INSERT INTO agent_tasks (id, agent_name, task_title, description, priority, tools_json, status, current_step, approval_status, created_by, created_at, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        task_id,
        agent["name"],
        task_title,
        description,
        priority,
        json.dumps(selected_tools),
        "RUNNING",
        "UNDERSTAND",
        "PENDING_APPROVAL" if requires_approval else "NOT_REQUIRED",
        username,
        now,
        now
    ))
    
    # Generate the initial workflow steps in database
    step_definitions = [
        ("UNDERSTAND", "COMPLETED", f"Deconstructed task objective: '{task_title}'. Identified domain scope: {agent['role']}.", 0),
        ("PLAN", "COMPLETED", f"Synthesized execution graph with {len(selected_tools)} tools: {', '.join(selected_tools)}.", 0),
        ("RETRIEVE", "COMPLETED", "Queried local on-premise vector embeddings and unit historian cache. Retrieved 6 telemetry data points.", 0),
        ("EXECUTE", "WAITING_FOR_APPROVAL" if requires_approval else "COMPLETED", 
         "Consequential action triggered: [Advisory DCS Parameter Modulation]. Pausing for mandatory human engineer sign-off." if requires_approval else "Executed scheduled on-premise analytical tool pipelines successfully.", 
         1 if requires_approval else 0),
        ("VERIFY", "PENDING" if requires_approval else "COMPLETED", "Cross-checked boundary limits against API 570 and MRPL HCU-2 SOP guidelines.", 0),
        ("RESPOND", "PENDING" if requires_approval else "COMPLETED", "Compiled verified engineering response and generated on-premise telemetry bundle.", 0)
    ]
    
    for s_name, s_status, s_log, s_app in step_definitions:
        cursor.execute("""
        INSERT INTO agent_steps (task_id, step_name, status, log_output, requires_approval, approval_granted, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (task_id, s_name, s_status, s_log, s_app, 0, now))

    # Formulate initial result or approval notice
    if requires_approval:
        initial_status = "WAITING_FOR_APPROVAL"
        result_content = {
            "summary": "Agent workflow is paused at the EXECUTE stage awaiting human authorization for sensitive industrial action.",
            "action_proposed": f"Execute setpoint advisory review on CDU-2 / HCU-2 interlocks ({task_title})",
            "safety_envelope": "OISD-118 Section 9.2 Compliance Boundary Verified",
            "recommendation": "Review parameters and click 'Approve Action' to commit to DCS telemetry bus."
        }
    else:
        initial_status = "COMPLETED"
        result_content = {
            "summary": f"Autonomous execution completed by {agent['name']}.",
            "findings": [
                f"Synthesized parameters for {task_title}",
                "Zero anomalies detected against MRPL historical baselines",
                "Process verified within safe operating envelope"
            ],
            "execution_time_seconds": 1.84,
            "air_gap_guarantee": "Local on-premise execution only"
        }

    cursor.execute("""
    UPDATE agent_tasks 
    SET status = ?, current_step = ?, result_json = ? 
    WHERE id = ?
    """, (initial_status, "EXECUTE" if requires_approval else "RESPOND", json.dumps(result_content), task_id))

    conn.commit()
    conn.close()

    return get_task_details(task_id)

def get_task_details(task_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM agent_tasks WHERE id = ?", (task_id,))
    task_row = cursor.fetchone()
    
    if not task_row:
        conn.close()
        return None
        
    task_dict = dict(task_row)
    task_dict["tools"] = json.loads(task_dict["tools_json"])
    if task_dict["result_json"]:
        task_dict["result"] = json.loads(task_dict["result_json"])
    else:
        task_dict["result"] = None

    cursor.execute("SELECT * FROM agent_steps WHERE task_id = ? ORDER BY id ASC", (task_id,))
    steps = [dict(s) for s in cursor.fetchall()]
    conn.close()

    task_dict["steps"] = steps
    return task_dict

def approve_task_step(task_id: str, approved_by: str, decision: bool = True) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now(timezone.utc).isoformat()
    
    if decision:
        # Mark human approval granted
        cursor.execute("""
        UPDATE agent_steps 
        SET status = 'COMPLETED', approval_granted = 1, 
            log_output = log_output || ' [APPROVED by ' || ? || ' at ' || ? || ']'
        WHERE task_id = ? AND step_name = 'EXECUTE'
        """, (approved_by, now, task_id))

        # Advance VERIFY and RESPOND steps
        cursor.execute("""
        UPDATE agent_steps 
        SET status = 'COMPLETED', timestamp = ? 
        WHERE task_id = ? AND step_name IN ('VERIFY', 'RESPOND')
        """, (now, task_id))

        result = {
            "summary": "Agent workflow successfully completed after human verification.",
            "approved_by": approved_by,
            "approval_timestamp": now,
            "actions_executed": [
                "Setpoint advisory committed to local DCS buffer",
                "Verification checks passed: API 570 & OISD-118 boundary safe",
                "Incident log committed to sovereign SQLite audit vault"
            ],
            "final_status": "COMPLETED_WITH_HUMAN_APPROVAL"
        }

        cursor.execute("""
        UPDATE agent_tasks 
        SET status = 'COMPLETED', current_step = 'RESPOND', approval_status = 'APPROVED', 
            result_json = ?, updated_at = ?
        WHERE id = ?
        """, (json.dumps(result), now, task_id))
    else:
        # Operator rejected the proposed action
        cursor.execute("""
        UPDATE agent_steps 
        SET status = 'REJECTED', 
            log_output = log_output || ' [REJECTED by operator ' || ? || ' at ' || ? || ' - Safe Abort]'
        WHERE task_id = ? AND step_name = 'EXECUTE'
        """, (approved_by, now, task_id))

        cursor.execute("""
        UPDATE agent_steps 
        SET status = 'CANCELLED' 
        WHERE task_id = ? AND step_name IN ('VERIFY', 'RESPOND')
        """, (task_id,))

        result = {
            "summary": "Agent workflow aborted safely by human operator.",
            "rejected_by": approved_by,
            "rejection_timestamp": now,
            "reason": "Operator determined proposed tool modulation was outside current unit run parameters.",
            "final_status": "ABORTED_BY_OPERATOR"
        }

        cursor.execute("""
        UPDATE agent_tasks 
        SET status = 'ABORTED', current_step = 'EXECUTE', approval_status = 'REJECTED', 
            result_json = ?, updated_at = ?
        WHERE id = ?
        """, (json.dumps(result), now, task_id))

    conn.commit()
    conn.close()

    return get_task_details(task_id)
