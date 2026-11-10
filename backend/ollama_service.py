import time
import httpx
from typing import Optional, Dict, Any, List
from app.core.config import OLLAMA_BASE_URL

# Configured Open-Weight Models Available in SentinelMind
CONFIGURED_MODELS = [
    {
        "id": "llama3.2:1b",
        "name": "Llama 3.2 (1B Compact)",
        "specialty": "Verified Local Open-Weight Model (Low Latency / Edge Verified)",
        "context_window": "128k",
        "parameters": "1.2 Billion",
        "quantization": "Q8_0 (1.3 GB)",
        "is_vision": False,
        "is_default": True,
        "recommended_for": ["Local Inference", "Realtime Text Analysis", "SOP Querying", "Rapid Diagnostics"]
    },
    {
        "id": "llama3.3:70b",
        "name": "Llama 3.3 (70B Instruct)",
        "specialty": "Deep Process Synthesis & Multi-System Safety Analysis",
        "context_window": "128k",
        "parameters": "70 Billion",
        "quantization": "Q4_K_M (42 GB)",
        "is_vision": False,
        "is_default": False,
        "recommended_for": ["Document understanding", "Summarization", "Deep Technical Analysis"]
    },
    {
        "id": "qwen2.5-coder:32b",
        "name": "Qwen 2.5 Coder (32B)",
        "specialty": "SCADA Scripts, Modbus Protocols & PyModbus Automation",
        "context_window": "32k",
        "parameters": "32.5 Billion",
        "quantization": "Q4_K_M (19 GB)",
        "is_vision": False,
        "is_default": False,
        "recommended_for": ["Code assistance", "Python Automation", "Telemetry Parsing"]
    },
    {
        "id": "mistral-nemo:12b",
        "name": "Mistral Nemo (12B)",
        "specialty": "Refinery Equipment Telemetry & FFT Vibration Summaries",
        "context_window": "64k",
        "parameters": "12 Billion",
        "quantization": "Q4_0 (7.1 GB)",
        "is_vision": False,
        "is_default": False,
        "recommended_for": ["Summarization", "Equipment Diagnostics"]
    },
    {
        "id": "gemma2:9b",
        "name": "Gemma 2 (9B)",
        "specialty": "OISD & API 570 Regulatory Compliance Verification",
        "context_window": "8k",
        "parameters": "9 Billion",
        "quantization": "Q4_K_M (5.4 GB)",
        "is_vision": False,
        "is_default": False,
        "recommended_for": ["Compliance Auditing", "Safety Checks"]
    },
    {
        "id": "granite3-dense:8b",
        "name": "Granite 3.0 Dense (8B)",
        "specialty": "Petrochemical Yield Optimization & Fractionator Balances",
        "context_window": "16k",
        "parameters": "8 Billion",
        "quantization": "Q4_0 (4.9 GB)",
        "is_vision": False,
        "is_default": False,
        "recommended_for": ["Yield Modeling", "Mass & Energy Balance"]
    },
    {
        "id": "llava:13b",
        "name": "LLaVA (13B Multimodal)",
        "specialty": "P&ID Schematic Reading, Thermographic Hot-Spot Detection",
        "context_window": "4k",
        "parameters": "13 Billion",
        "quantization": "Q4_K_M (7.9 GB)",
        "is_vision": True,
        "is_default": False,
        "recommended_for": ["Image understanding", "P&ID Schematics", "Visual Inspection"]
    }
]

async def check_ollama_status() -> Dict[str, Any]:
    """Check whether local Ollama engine is running on localhost:11434 or 127.0.0.1:11434 and list actual models."""
    start_time = time.time()
    urls_to_try = [OLLAMA_BASE_URL, "http://127.0.0.1:11434", "http://localhost:11434"]
    seen = set()
    endpoints = [u for u in urls_to_try if not (u in seen or seen.add(u))]

    last_error = None
    for ep in endpoints:
        try:
            async with httpx.AsyncClient(timeout=3.5) as client:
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
                        "available_models": installed_names,
                        "model_count": len(formatted_models),
                        "default_model": default_to_use,
                        "target_model_installed": is_target_installed,
                        "active_mode": "REAL_LOCAL_INFERENCE",
                        "latency_ms": latency_ms,
                        "message": f"Local Ollama daemon ONLINE at {ep} with {len(formatted_models)} model(s) installed: {', '.join(installed_names)}."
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
        "available_models": [],
        "model_count": 0,
        "default_model": "llama3.2:1b",
        "active_mode": "DEMO_MODE_ACTIVE",
        "error_detail": str(last_error) if last_error else "All local loopback endpoints unreachable",
        "message": f"Local Ollama daemon OFFLINE at {OLLAMA_BASE_URL}. Running in deterministic on-premise demonstration mode."
    }

def route_task(
    prompt: str,
    has_image: bool = False,
    requested_model: Optional[str] = None,
    available_models: Optional[List[str]] = None
) -> Dict[str, str]:
    """
    Model Router Architecture:
    1. Analyzes user prompt and input modalities
    2. Identifies task category
    3. Checks available installed models (prefers installed real models like llama3.2:1b)
    4. Explains selection rationale
    """
    p_lower = prompt.lower()
    avail = available_models or []

    # If user pinned an exact model
    if requested_model and requested_model != "auto":
        is_installed = any(requested_model in m for m in avail)
        return {
            "selected_model": requested_model,
            "task_type": "Manual Selection",
            "reason": f"Manually selected by operator. (Installed locally: {'YES' if is_installed else 'SIMULATED DEMO'})"
        }

    # When Ollama has models installed (e.g. llama3.2:1b)
    if avail:
        # Check if requested model exists
        if "llama3.2:1b" in avail or any("llama3.2:1b" in m for m in avail):
            real_model = "llama3.2:1b"
            if has_image and any("llava" in m for m in avail):
                real_model = next(m for m in avail if "llava" in m)
                return {
                    "selected_model": real_model,
                    "task_type": "Image understanding",
                    "reason": f"Multimodal image input detected. Routed to installed vision model '{real_model}'."
                }
            return {
                "selected_model": real_model,
                "task_type": "Local Engineering Inference",
                "reason": f"Routed to verified local Ollama installation running '{real_model}' for zero-latency sovereign inference."
            }

    # Fallback to configured catalog with demo routing
    if has_image:
        return {
            "selected_model": "llava:13b",
            "task_type": "Image understanding",
            "reason": "Multimodal visual inputs detected. Routed to LLaVA 13B vision-language pipeline for P&ID / thermal analysis."
        }

    if any(k in p_lower for k in ["code", "script", "python", "modbus", "scada", "api", "function", "sql"]):
        return {
            "selected_model": "qwen2.5-coder:32b",
            "task_type": "Code assistance",
            "reason": "Code synthesis or SCADA scripting detected. Routed to Qwen 2.5 Coder 32B."
        }
    elif any(k in p_lower for k in ["summarize", "summary", "brief", "digest", "abstract"]):
        return {
            "selected_model": "mistral-nemo:12b",
            "task_type": "Summarization",
            "reason": "Technical summarization requested. Routed to Mistral Nemo 12B."
        }
    elif any(k in p_lower for k in ["sop", "emergency", "shutdown", "reactor", "safety", "interlock", "depressurization", "hcu"]):
        return {
            "selected_model": "llama3.3:70b",
            "task_type": "Document understanding",
            "reason": "High-risk refinery safety SOP detected. Routed to Llama 3.3 70B for deep causal verification."
        }
    else:
        return {
            "selected_model": "llama3.2:1b",
            "task_type": "Text analysis",
            "reason": "Standard engineering query. Routed to default Llama 3.2 1B on-premise engine."
        }

async def generate_response(
    prompt: str,
    model_id: str,
    context: Optional[str] = None,
    temperature: float = 0.3,
    task_info: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Executes inference via local Ollama if online.
    Never silently uses public cloud APIs.
    If Ollama is unavailable, clearly labels response as DEMO MODE.
    """
    start_time = time.time()
    ollama_stat = await check_ollama_status()
    
    # 1. Attempt live Ollama inference if online and model is installed
    if ollama_stat["online"]:
        available = ollama_stat.get("available_models", [])
        
        # Match exact model or default to llama3.2:1b
        model_to_use = model_id
        if model_id not in available and not any(model_id.split(":")[0] in m for m in available):
            # If requested model is not installed, use the installed model (e.g. llama3.2:1b)
            model_to_use = ollama_stat.get("default_model", "llama3.2:1b")

        try:
            system_msg = (
                "You are SentinelMind, a sovereign on-premise AI workbench deployed at "
                "Mangalore Refinery and Petrochemicals Limited (MRPL). Provide concise, "
                "technically accurate industrial engineering responses."
            )
            if context:
                system_msg += f"\n\nContext Document Excerpts:\n{context}"

            messages = [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt}
            ]

            async with httpx.AsyncClient(timeout=45.0) as client:
                res = await client.post(
                    f"{OLLAMA_BASE_URL}/api/chat",
                    json={
                        "model": model_to_use,
                        "messages": messages,
                        "stream": False,
                        "options": {"temperature": temperature}
                    }
                )
                if res.status_code == 200:
                    data = res.json()
                    response_text = data.get("message", {}).get("content", "")
                    elapsed = round((time.time() - start_time) * 1000, 2)
                    return {
                        "text": response_text,
                        "model_used": model_to_use,
                        "is_simulated": False,
                        "latency_ms": elapsed,
                        "task_routing": task_info,
                        "sovereign_status": f"REAL LOCAL OLLAMA INFERENCE ({model_to_use})"
                    }
        except Exception:
            pass

    # 2. Deterministic Sovereign On-Premise Demonstration Response (clearly labeled)
    elapsed = round((time.time() - start_time) * 1000 + 120, 2)
    demo_text = generate_deterministic_response(prompt, model_id, context)
    
    return {
        "text": demo_text,
        "model_used": model_id,
        "is_simulated": True,
        "latency_ms": elapsed,
        "task_routing": task_info,
        "sovereign_status": "DEMO MODE (Ollama offline/model not pulled)"
    }

def generate_deterministic_response(prompt: str, model_id: str, context: Optional[str] = None) -> str:
    p_lower = prompt.lower()
    
    prefix = "[DEMO SIMULATION MODE - Ollama offline]\n\n"

    if "emergency" in p_lower or "hydrocracker" in p_lower or "hcu" in p_lower or "depressuriz" in p_lower:
        return prefix + (
            "### [MRPL HCU-2 SOP Verification - Ref: Rev 4, Sec 4.1]\n\n"
            "**Emergency Depressurization Protocol for High-Pressure Loop:**\n\n"
            "1. **Trigger Criteria:** Thermal runaway in HCU-2 reactor bed exceeding $\\Delta T > 15^\\circ\\text{C/min}$ or skin thermocouple reading $> 445^\\circ\\text{C}$.\n"
            "2. **Actuation:** Immediately actuate Emergency Depressurization Valves (**EDPV-101A/B**) from DCS Console 4 or field emergency push button **PB-402**.\n"
            "3. **Depressurization Rate:** Target rate is **21 bar/minute** directed to the high-pressure flare header. Rate must strictly respect Minimum Design Metal Temperature (MDMT) of $-29^\\circ\\text{C}$ to avoid brittle fracture.\n"
            "4. **Interlocks:**\n"
            "   - Hydrogen recycle compressor (**C-201**) trips automatically within **3 seconds**.\n"
            "   - Emergency quench valves (**XV-204 to XV-208**) stroke to $100\\%$ full open within **4.5 seconds** to flood catalyst beds with cold treat gas.\n"
            "   - Furnace firing ramps immediately down to pilot burners.\n\n"
            "*Compliance Note: On-premise demonstration mode.*"
        )
    elif "cdu" in p_lower or "furnace" in p_lower or "cot" in p_lower:
        return prefix + (
            "### [MRPL CDU-2 Atmospheric Furnace Operating Limits]\n\n"
            "- **Coil Outlet Temperature (COT):** Normal target: $355^\\circ\\text{C} - 362^\\circ\\text{C}$. Absolute High Trip interlock set at **$368^\\circ\\text{C}$**.\n"
            "- **Tube Metal Temperatures (TMT):** Radiative passes must never exceed **$540^\\circ\\text{C}$** to prevent tube sag and carburization.\n"
            "- **Furnace Arch Draft:** Regulated at **$-2.5\\text{ mm }\\text{H}_2\\text{O}$** under forced-draft damper modulation.\n"
            "- **Combustion O2:** Optimal excess oxygen is **$2.2\\% - 3.0\\%$** at convection bank inlet.\n\n"
            "**Recommended Operator Action:** If coil outlet temperature exceeds $363^\\circ\\text{C}$, throttle pass control valves FCV-101 through 104 symmetrically and inspect draft differential across convection dampers."
        )
    elif "code" in p_lower or "modbus" in p_lower or "scada" in p_lower:
        return prefix + (
            "```python\n"
            "# MRPL SCADA Telemetry Collector - PyModbus TCP Bridge\n"
            "import time\n"
            "from pymodbus.client import ModbusTcpClient\n\n"
            "class RefinerySCADAClient:\n"
            "    def __init__(self, host: str = '10.14.22.10', port: int = 502):\n"
            "        self.client = ModbusTcpClient(host, port=port, timeout=3)\n\n"
            "    def read_cdu_temperature_registers(self, start_addr: int = 40100, count: int = 4):\n"
            "        if not self.client.connect():\n"
            "            raise ConnectionError('Refinery SCADA Subnet unreachable')\n"
            "        result = self.client.read_holding_registers(start_addr, count, slave=1)\n"
            "        if result.isError():\n"
            "            return {'error': 'Modbus exception during register read'}\n"
            "        temperatures = [val * 0.1 for val in result.registers]\n"
            "        return {\n"
            "            'CDU2_COT_Pass_A': temperatures[0],\n"
            "            'CDU2_COT_Pass_B': temperatures[1],\n"
            "            'Furnace_Arch_Temp': temperatures[2],\n"
            "            'Stack_Exit_Temp': temperatures[3]\n"
            "        }\n"
            "```"
        )
    else:
        return prefix + (
            f"### [SentinelMind Sovereign Engine Response]\n\n"
            f"**Model:** `{model_id}` | **Environment:** MRPL Industrial Workbench (Demo Mode)\n\n"
            f"Query processed locally: *\"{prompt}\"*.\n\n"
            "To activate live foundation model inference, start local Ollama with `llama3.2:1b` at http://localhost:11434."
        )
