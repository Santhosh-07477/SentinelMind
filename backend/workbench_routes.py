import uuid
import json
from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.security.auth import get_current_user
from app.core.database import get_db_connection
from app.services.ollama_service import (
    CONFIGURED_MODELS, route_task, generate_response, check_ollama_status
)
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/workbench", tags=["AI Workbench"])

class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    prompt: str
    model: Optional[str] = "auto"
    temperature: Optional[float] = 0.3
    context_doc_ids: Optional[List[int]] = None
    has_image: Optional[bool] = False

class NewConversationRequest(BaseModel):
    title: Optional[str] = "Refinery Analysis Session"
    model: Optional[str] = "auto"

@router.get("/models")
async def get_models():
    ollama_stat = await check_ollama_status()
    installed_names = [m["name"] for m in ollama_stat.get("installed_models", [])]

    models_list = []
    for m in CONFIGURED_MODELS:
        m_copy = dict(m)
        m_copy["is_installed"] = any(m["id"] in name or name in m["id"] for name in installed_names)
        models_list.append(m_copy)

    for inst in ollama_stat.get("installed_models", []):
        if not any(inst["name"] == m["id"] for m in models_list):
            models_list.insert(0, {
                "id": inst["name"],
                "name": f"{inst['name']} (Locally Installed)",
                "specialty": f"Locally Installed Ollama Model ({inst.get('parameters', 'N/A')})",
                "context_window": "128k",
                "parameters": inst.get("parameters", "Local"),
                "quantization": inst.get("quantization", "N/A"),
                "is_vision": False,
                "is_default": inst["name"] == "llama3.2:1b",
                "is_installed": True,
                "recommended_for": ["Local Inference"]
            })

    return {
        "models": models_list,
        "ollama_status": ollama_stat,
        "default_model": ollama_stat.get("default_model", "llama3.2:1b"),
        "active_mode": "LIVE_OLLAMA" if ollama_stat["online"] else "SOVEREIGN_ON_PREM_DEMO_ENGINE"
    }

@router.get("/templates")
def get_prompt_templates():
    return [
        {
            "id": "cdu_cot",
            "category": "Furnace Diagnostics",
            "title": "CDU-2 Furnace Coil Outlet Temp Alert",
            "prompt": "Evaluate CDU-2 furnace pass A coil outlet temperature at 363.5°C with negative draft -2.1 mm H2O. Cite permissible OISD-118 operating envelopes and advise burner throttle steps."
        },
        {
            "id": "hcu_quench",
            "category": "Emergency Procedures",
            "title": "Hydrocracker Emergency Quench Interlock",
            "prompt": "What are the exact step-by-step DCS interlock triggers for EDPV-101A/B and XV-204 quench valves during an HCU-2 bed runaway exceeding 15°C/min delta-T?"
        },
        {
            "id": "scada_code",
            "category": "SCADA Automation",
            "title": "PyModbus Tank Gauging Bridge",
            "prompt": "Write a secure Python script using PyModbus TCP to poll holding registers 40100 through 40104 from CDU-2 telemetry PLC at 10.14.22.10."
        },
        {
            "id": "cems_audit",
            "category": "Environmental Compliance",
            "title": "KSPCB SO2 Stack Emission Limits",
            "prompt": "Summarize continuous emission monitoring limits for refinery sulfur recovery and flaring events under Karnataka State Pollution Control Board guidelines."
        }
    ]

@router.get("/conversations")
def get_conversations(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, title, model, created_at, updated_at 
    FROM conversations 
    WHERE user_id = ? OR username = ?
    ORDER BY updated_at DESC
    """, (current_user["id"], current_user["username"]))
    convs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return convs

@router.post("/conversations")
def create_conversation(req: NewConversationRequest, current_user: dict = Depends(get_current_user)):
    conv_id = f"CONV-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc).isoformat()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO conversations (id, title, user_id, username, model, created_at, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (conv_id, req.title or "New Technical Session", current_user["id"], current_user["username"], req.model or "auto", now, now))
    conn.commit()
    conn.close()

    return {"id": conv_id, "title": req.title, "model": req.model, "created_at": now}

@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: str, current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, conversation_id, sender, content, model, metadata_json, created_at 
    FROM messages 
    WHERE conversation_id = ? 
    ORDER BY id ASC
    """, (conversation_id,))
    raw_msgs = cursor.fetchall()
    conn.close()

    messages = []
    for m in raw_msgs:
        m_dict = dict(m)
        if m_dict["metadata_json"]:
            m_dict["metadata"] = json.loads(m_dict["metadata_json"])
        else:
            m_dict["metadata"] = None
        messages.append(m_dict)
    return messages

@router.post("/chat")
async def chat_interaction(req: ChatRequest, current_user: dict = Depends(get_current_user)):
    now = datetime.now(timezone.utc).isoformat()
    
    # 1. Resolve or create conversation
    conv_id = req.conversation_id
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if not conv_id:
        conv_id = f"CONV-{uuid.uuid4().hex[:8].upper()}"
        first_few = req.prompt[:36] + ("..." if len(req.prompt) > 36 else "")
        cursor.execute("""
        INSERT INTO conversations (id, title, user_id, username, model, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (conv_id, first_few, current_user["id"], current_user["username"], req.model or "auto", now, now))
    
    # 2. Record User Message
    cursor.execute("""
    INSERT INTO messages (conversation_id, sender, content, model, metadata_json, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (conv_id, "user", req.prompt, req.model, None, now))
    
    # 3. Model Router Logic
    ollama_stat = await check_ollama_status()
    routing_decision = route_task(
        prompt=req.prompt,
        has_image=req.has_image or False,
        requested_model=req.model,
        available_models=ollama_stat.get("available_models", [])
    )
    selected_model_id = routing_decision["selected_model"]

    # 4. Generate Local AI Response
    ai_result = await generate_response(
        prompt=req.prompt,
        model_id=selected_model_id,
        temperature=req.temperature or 0.3,
        task_info=routing_decision
    )

    metadata = {
        "router": routing_decision,
        "is_simulated": ai_result["is_simulated"],
        "latency_ms": ai_result["latency_ms"],
        "sovereign_status": ai_result["sovereign_status"],
        "external_calls": 0
    }

    # 5. Record Assistant Message
    cursor.execute("""
    INSERT INTO messages (conversation_id, sender, content, model, metadata_json, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (conv_id, "assistant", ai_result["text"], selected_model_id, json.dumps(metadata), now))

    # Update conversation timestamp
    cursor.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))
    
    conn.commit()
    conn.close()

    # Audit logging
    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="INFERENCE_COMPLETED",
        category="MODEL",
        severity="INFO",
        details=f"Prompt routed to '{selected_model_id}' ({routing_decision['task_type']}). Response generated locally in {ai_result['latency_ms']}ms. Cloud calls: 0."
    )

    return {
        "conversation_id": conv_id,
        "response": ai_result["text"],
        "model_used": selected_model_id,
        "router_info": routing_decision,
        "is_simulated": ai_result["is_simulated"],
        "latency_ms": ai_result["latency_ms"],
        "metadata": metadata
    }
