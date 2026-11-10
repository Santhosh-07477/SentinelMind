import time
import httpx
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from app.core.config import OLLAMA_BASE_URL, DEFAULT_MODEL
from app.security.auth import get_current_user
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/ollama", tags=["Real Local Ollama Integration"])

class OllamaChatRequest(BaseModel):
    prompt: Optional[str] = None
    model: Optional[str] = "llama3.2:1b"
    messages: Optional[List[Dict[str, str]]] = None
    temperature: Optional[float] = 0.3
    context: Optional[str] = None

@router.get("/status")
async def get_ollama_status():
    """
    Checks connection to local Ollama daemon at http://localhost:11434/api/tags
    Returns actual installed models and connectivity metrics.
    """
    start_time = time.time()
    urls_to_try = [OLLAMA_BASE_URL, "http://127.0.0.1:11434", "http://localhost:11434"]
    # Deduplicate while preserving order
    seen = set()
    endpoints = [u for u in urls_to_try if not (u in seen or seen.add(u))]

    last_error = None
    for ep in endpoints:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(f"{ep}/api/tags")
                latency_ms = round((time.time() - start_time) * 1000, 1)

                if resp.status_code == 200:
                    data = resp.json()
                    raw_models = data.get("models", [])
                    
                    formatted_models = []
                    for m in raw_models:
                        m_name = m.get("name") or m.get("model")
                        details = m.get("details", {})
                        size_mb = round(m.get("size", 0) / (1024 * 1024), 1)
                        formatted_models.append({
                            "name": m_name,
                            "size_mb": size_mb,
                            "parameters": details.get("parameter_size", "Unknown"),
                            "quantization": details.get("quantization_level", "Unknown"),
                            "family": details.get("family", "llama"),
                            "modified_at": m.get("modified_at")
                        })

                    installed_names = [m["name"] for m in formatted_models]
                    target_model = "llama3.2:1b"
                    is_target_installed = any(target_model in name for name in installed_names)
                    default_to_use = target_model if is_target_installed else (installed_names[0] if installed_names else target_model)

                    return {
                        "online": True,
                        "reachable": True,
                        "status": "ONLINE",
                        "endpoint": ep,
                        "installed_models": formatted_models,
                        "model_count": len(formatted_models),
                        "default_model": default_to_use,
                        "target_model_installed": is_target_installed,
                        "active_mode": "REAL_LOCAL_INFERENCE",
                        "latency_ms": latency_ms,
                        "message": f"Ollama is ONLINE at {ep}. Found {len(formatted_models)} installed model(s): {', '.join(installed_names)}."
                    }
        except Exception as e:
            last_error = e
            continue

    return {
        "online": False,
        "reachable": False,
        "status": "OFFLINE",
        "endpoint": OLLAMA_BASE_URL,
        "installed_models": [],
        "model_count": 0,
        "default_model": "llama3.2:1b",
        "active_mode": "DEMO_MODE_ACTIVE",
        "error_detail": str(last_error) if last_error else "All local loopback endpoints unreachable",
        "message": f"Ollama is OFFLINE at {OLLAMA_BASE_URL}. Running in sovereign deterministic demonstration mode."
    }

@router.post("/chat")
async def chat_with_ollama(
    req: OllamaChatRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Sends user prompt directly to real local Ollama at http://localhost:11434/api/chat.
    Never silently falls back to public cloud APIs.
    """
    model_to_use = req.model or "llama3.2:1b"

    # Prepare chat messages
    messages = []
    if req.messages:
        messages = req.messages
    elif req.prompt:
        system_content = (
            "You are SentinelMind, an on-premise industrial AI assistant deployed at "
            "Mangalore Refinery and Petrochemicals Limited (MRPL). Provide precise, technically sound answers "
            "respecting refinery safety and engineering standards."
        )
        if req.context:
            system_content += f"\n\nContext Document Excerpts:\n{req.context}"
        
        messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": req.prompt}
        ]
    else:
        raise HTTPException(status_code=400, detail="Either 'prompt' or 'messages' must be provided.")

    start_time = time.time()
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": model_to_use,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": req.temperature if req.temperature is not None else 0.3
                    }
                }
            )

            if resp.status_code == 200:
                data = resp.json()
                assistant_message = data.get("message", {}).get("content", "")
                elapsed_ms = round((time.time() - start_time) * 1000, 1)

                # Record successful local inference audit
                record_audit(
                    username=current_user["username"],
                    user_id=current_user["id"],
                    action="REAL_OLLAMA_INFERENCE",
                    category="MODEL",
                    severity="INFO",
                    details=f"Real on-premise Ollama inference using '{model_to_use}' completed in {elapsed_ms}ms. Tokens evaluated: {data.get('eval_count', 'N/A')}.",
                    status="SUCCESS"
                )

                return {
                    "response": assistant_message,
                    "model": model_to_use,
                    "model_used": model_to_use,
                    "is_simulated": False,
                    "latency_ms": elapsed_ms,
                    "total_duration_ns": data.get("total_duration"),
                    "eval_count": data.get("eval_count"),
                    "done_reason": data.get("done_reason"),
                    "status": "ONLINE"
                }
            else:
                error_body = resp.text
                raise HTTPException(
                    status_code=resp.status_code,
                    detail=f"Ollama server returned error {resp.status_code}: {error_body}"
                )

    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail=f"Ollama daemon is OFFLINE at {OLLAMA_BASE_URL}. Real inference unavailable. Please start Ollama or switch to Demo Mode."
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Ollama local inference request timed out (>60s)."
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Local Ollama communication error: {str(e)}"
        )
