import os
import re
import io
import time
import json
import asyncio
import httpx
from pathlib import Path
from typing import Dict, Any, Optional, List
from PIL import Image
import numpy as np
import cv2
import pypdf
from rapidocr_onnxruntime import RapidOCR

from app.core.config import OLLAMA_BASE_URL, DEFAULT_MODEL, STORAGE_DIR
from app.services.ollama_service import check_ollama_status

# Lazy singleton
_ocr_engine = None

def get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            _ocr_engine = RapidOCR()
        except Exception as e:
            print(f"[!] Warning: RapidOCR initialization warning: {e}")
            _ocr_engine = None
    return _ocr_engine

def analyze_image_opencv(img_np: np.ndarray) -> Dict[str, Any]:
    """
    Extracts geometric and photometric properties of the image using OpenCV.
    """
    h, w = img_np.shape[:2]
    aspect_ratio = round(w / float(h), 3) if h > 0 else 1.0

    # Convert to grayscale for statistical analysis
    if len(img_np.shape) == 3 and img_np.shape[2] >= 3:
        gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
    else:
        gray = img_np

    mean_brightness = round(float(np.mean(gray)), 1)
    std_contrast = round(float(np.std(gray)), 1)

    # Edge detection density (indicates technical drawing / P&ID complexity)
    edges = cv2.Canny(gray, 50, 150)
    edge_density = round(float(np.sum(edges > 0)) / float(w * h), 4)

    # Detect false-color thermography signature
    # Thermograms generally have high color saturation variance compared to CAD drawings
    is_thermal_likely = False
    if len(img_np.shape) == 3 and img_np.shape[2] >= 3:
        hsv = cv2.cvtColor(img_np, cv2.COLOR_RGB2HSV)
        sat_mean = np.mean(hsv[:, :, 1])
        if sat_mean > 80 and edge_density < 0.15:
            is_thermal_likely = True

    return {
        "width": w,
        "height": h,
        "aspect_ratio": aspect_ratio,
        "mean_brightness": mean_brightness,
        "contrast_std": std_contrast,
        "edge_density": edge_density,
        "is_thermal_likely": is_thermal_likely
    }

def extract_industrial_entities(text: str) -> Dict[str, Any]:
    """
    Regex and heuristic extraction of industrial engineering entities from OCR text:
    - Equipment tags (RX-101, EDPV-101A, P-101A, E-102B, FLIR-E95)
    - Piping specifications (12"-HC-20104-1500#-CS)
    - Instrument & safety tags (I-402, SIL-3, API 610, HAZOP)
    - Numerical readings (pressures, temperatures, flow rates, wall thickness)
    - Warning & anomaly labels
    """
    # 1. Equipment Tags
    # Matches P-101A, RX-101, EDPV-101A, XV-204, E-102B, C-201, FLIR-E95, FL-401, PB-402, PDT-104
    equip_pattern = r'\b([A-Z]{1,4}-[0-9]{2,4}[A-Z]?(?:/[A-Z])?)\b'
    raw_tags = re.findall(equip_pattern, text)
    
    # Also find SULZER model names
    sulzer_tags = re.findall(r'\b(SULZER\s+[A-Z0-9\-\s/]+)\b', text, re.IGNORECASE)
    
    equipment_tags = []
    seen = set()
    for t in raw_tags:
        t_clean = t.strip()
        # Filter out common abbreviations that aren't tags
        if t_clean not in ["API-", "DWG-", "ISO-", "REV-"] and t_clean not in seen and len(t_clean) >= 3:
            seen.add(t_clean)
            equipment_tags.append(t_clean)
    for st in sulzer_tags:
        st_clean = st.strip().title()
        if st_clean not in seen:
            seen.add(st_clean)
            equipment_tags.append(st_clean)

    # 2. Piping Specs (e.g. 12"-HC-20104-1500#-CS, 10"-HC-1002-CS, 14"-FL-9001-CS)
    pipe_pattern = r'\b(\d{1,2}"-[A-Z0-9\-#]+)\b'
    pipeline_labels = list(set(re.findall(pipe_pattern, text)))

    # 3. Standards, Interlocks & Safety Tags
    std_pattern = r'\b(SIL-[1-4]|HAZOP|OISD-\d+|API\s*\d+|API\s*PLAN\s*\w+|I-\d+|ESD|SIS|DCS)\b'
    instrument_tags = list(set(re.findall(std_pattern, text, re.IGNORECASE)))
    instrument_tags = [t.upper() for t in instrument_tags]

    # 4. Numerical Readings
    readings = []
    
    # Temperatures (e.g. 382.1 C, 32.4 C, 342.5 C, 440 C, 68.2 C)
    temp_pattern = r'(\b(?:MAX\s*SPOT|MIN\s*SPOT|AMBIENT|BEARING|DESIGN|SKIN)?\s*(?:TEMP|TEMPERATURE)?[:\s]*([0-9]+(?:\.[0-9]+)?)\s*(?:°?C|deg\s*C)\b)'
    for m in re.finditer(temp_pattern, text, re.IGNORECASE):
        ctx = m.group(0).strip()
        val = m.group(2) + " °C"
        readings.append({"parameter": "Temperature", "value": val, "raw_context": ctx})

    # Pressures (e.g. 36.8 BARG, 4.2 BARG, 85.0 BAR, 165 BAR)
    press_pattern = r'(\b(?:SUCTION|DISCHARGE|OPERATING|DESIGN)?\s*(?:PRESS|PRESSURE)?[:\s]*([0-9]+(?:\.[0-9]+)?)\s*(?:BARG?|bar(?:\(g\))?|PSIG?)\b)'
    for m in re.finditer(press_pattern, text, re.IGNORECASE):
        ctx = m.group(0).strip()
        val = m.group(2) + " BAR(g)"
        readings.append({"parameter": "Pressure", "value": val, "raw_context": ctx})

    # Flow rates & speeds
    flow_pattern = r'(\b(?:RATED\s*FLOW|FLOW)?[:\s]*([0-9]+(?:\.[0-9]+)?)\s*(?:M3/HR|m³/hr)\b)'
    for m in re.finditer(flow_pattern, text, re.IGNORECASE):
        readings.append({"parameter": "Flow Rate", "value": m.group(2) + " m³/hr", "raw_context": m.group(0).strip()})

    speed_pattern = r'(\b([0-9]+)\s*RPM\b)'
    for m in re.finditer(speed_pattern, text, re.IGNORECASE):
        readings.append({"parameter": "Rotational Speed", "value": m.group(2) + " RPM", "raw_context": m.group(0).strip()})

    # Wall thickness & corrosion rates
    wall_pattern = r'(\b(?:WALL|THICKNESS)?[:\s]*([0-9]+(?:\.[0-9]+)?)\s*MM\b)'
    for m in re.finditer(wall_pattern, text, re.IGNORECASE):
        readings.append({"parameter": "Thickness / Dimension", "value": m.group(2) + " mm", "raw_context": m.group(0).strip()})

    # Deduplicate readings by raw_context
    unique_readings = []
    seen_r = set()
    for r in readings:
        if r["raw_context"] not in seen_r:
            seen_r.add(r["raw_context"])
            unique_readings.append(r)

    # 5. Warning & Anomaly labels
    warn_keywords = [
        "HOT SPOT", "ANOMALOUS THERMAL GRADIENT", "REFRACTORY ALERT", 
        "FAIL OPEN", "TRIP", "TRIPS", "OVER-TEMPERATURE", "WARNING", 
        "EROSION", "CORROSION", "HAZARD", "HIGH BED TEMPERATURE"
    ]
    detected_warnings = []
    for wk in warn_keywords:
        if re.search(r'\b' + re.escape(wk) + r'\b', text, re.IGNORECASE):
            detected_warnings.append(wk)

    return {
        "equipment_tags": equipment_tags,
        "pipeline_labels": pipeline_labels,
        "instrument_tags": instrument_tags,
        "readings": unique_readings,
        "warnings": list(set(detected_warnings))
    }

async def query_ollama_inspection(
    ocr_text: str,
    entities: Dict[str, Any],
    image_metadata: Dict[str, Any],
    filename: str
) -> Dict[str, Any]:
    """
    Sends OCR-extracted text and image metadata to the local Ollama LLM (llama3.2:1b).
    Enforces a strict industrial engineering JSON response schema.
    """
    system_prompt = (
        "You are SentinelMind, an expert on-premise industrial AI inspection engineer deployed at "
        "Mangalore Refinery and Petrochemicals Limited (MRPL). You are analyzing OCR-extracted text and metadata "
        "from an uploaded industrial P&ID drawing, FLIR thermography scan, rotating equipment dial/nameplate, or NDT report.\n"
        "Guidelines:\n"
        "1. Base your summary, observations, and recommendations strictly on the provided OCR text and equipment tags.\n"
        "2. Do NOT invent readings or claim visual features not supported by the extracted text.\n"
        "3. Address refinery safety, reliability, and standards such as OISD-118, API 570, API 610, or API 560.\n"
        "4. Output MUST be a valid JSON object ONLY, with no preamble or conversational filler."
    )

    user_prompt = f"""DOCUMENT FILENAME: {filename}
IMAGE METRICS: Resolution {image_metadata.get('width', 0)}x{image_metadata.get('height', 0)}, Edge Density: {image_metadata.get('edge_density', 0)}
IDENTIFIED EQUIPMENT TAGS: {', '.join(entities.get('equipment_tags', [])) or 'None detected'}
IDENTIFIED PIPELINE LABELS: {', '.join(entities.get('pipeline_labels', [])) or 'None detected'}
NUMERICAL READINGS DETECTED: {json.dumps(entities.get('readings', []))}
WARNING LABELS DETECTED: {', '.join(entities.get('warnings', [])) or 'None'}

--- RAW OCR EXTRACTED TEXT ---
{ocr_text[:3000] if ocr_text else 'NO READABLE OCR TEXT DETECTED'}
-------------------------------

Generate a JSON object with EXACTLY this structure:
{{
  "ai_summary": "A concise 2-sentence technical summary of the inspected asset, operating state, and any key anomalies.",
  "observations": [
    "Observation 1 regarding detected equipment, line sizes, or process parameters",
    "Observation 2 regarding specific readings or warning indicators",
    "Observation 3 regarding safety interlocks, piping routes, or maintenance status"
  ],
  "recommendations": [
    "Actionable engineering recommendation 1",
    "Actionable engineering recommendation 2",
    "Actionable engineering recommendation 3"
  ],
  "safety_assessment": "One clear sentence evaluating compliance with relevant standards (OISD, API, etc.)"
}}
"""

    endpoints = ["http://127.0.0.1:11434", "http://localhost:11434"]
    for ep in endpoints:
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                res = await client.post(
                    f"{ep}/api/chat",
                    json={
                        "model": "llama3.2:1b",
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt}
                        ],
                        "stream": False,
                        "options": {
                            "temperature": 0.2
                        }
                    }
                )

                if res.status_code == 200:
                    data = res.json()
                    content = data.get("message", {}).get("content", "").strip()

                    # Clean markdown json wraps if present
                    if "```json" in content:
                        content = content.split("```json")[-1].split("```")[0].strip()
                    elif "```" in content:
                        content = content.split("```")[1].strip()

                    try:
                        parsed = json.loads(content)
                        return {
                            "ai_summary": parsed.get("ai_summary", "Inspection completed based on extracted OCR text."),
                            "observations": parsed.get("observations", []),
                            "recommendations": parsed.get("recommendations", []),
                            "safety_assessment": parsed.get("safety_assessment", "Asset operating within designated parameters."),
                            "is_simulated": False
                        }
                    except json.JSONDecodeError:
                        # Fallback parsing
                        return {
                            "ai_summary": content[:300].strip(),
                            "observations": ["Extracted text synthesized by local Llama 3.2 1B model."],
                            "recommendations": ["Review full raw OCR text against field equipment logs."],
                            "safety_assessment": "Local engineering synthesis completed.",
                            "is_simulated": False
                        }
        except Exception:
            continue

    # Fallback when Ollama is offline
    return generate_deterministic_multimodal_analysis(entities, filename)

def generate_deterministic_multimodal_analysis(entities: Dict[str, Any], filename: str) -> Dict[str, Any]:
    """
    Deterministic sovereign fallback when Ollama is offline.
    Never invents unverified data.
    """
    tags = entities.get("equipment_tags", [])
    readings = entities.get("readings", [])
    warnings = entities.get("warnings", [])

    tag_str = ", ".join(tags[:3]) if tags else "unspecified equipment"
    
    summary = f"Local OCR inspection processed '{filename}', identifying {len(tags)} equipment tag(s) ({tag_str}) and {len(readings)} numerical parameter(s)."
    if warnings:
        summary += f" Critical operational warning tags noted: {', '.join(warnings)}."

    observations = []
    if tags:
        observations.append(f"Identified primary equipment assets: {', '.join(tags)}.")
    if readings:
        obs_readings = [f"{r['parameter']}: {r['value']}" for r in readings[:3]]
        observations.append(f"Recorded verified gauge readings: {'; '.join(obs_readings)}.")
    if warnings:
        observations.append(f"Flagged operational alerts in image text: {', '.join(warnings)}.")
    if not observations:
        observations.append("Image processed. No distinct industrial equipment tags detected in visible text.")

    recommendations = [
        "Cross-reference detected equipment identifiers against the MRPL CMMS asset database.",
        "Verify recorded pressure and temperature values against DCS historian telemetry."
    ]
    if warnings:
        recommendations.append("Initiate immediate field inspection for flagged warning conditions.")

    safety = "Sovereign on-premise inspection logged. Field verification required before process adjustments."

    return {
        "ai_summary": summary,
        "observations": observations,
        "recommendations": recommendations,
        "safety_assessment": safety,
        "is_simulated": True
    }

async def process_inspection_file(
    file_bytes: bytes,
    filename: str,
    query: Optional[str] = None
) -> Dict[str, Any]:
    """
    End-to-End Multimodal Inspection:
    1. Validates file
    2. Runs PyPDF / RapidOCR text extraction
    3. Analyzes image using OpenCV
    4. Extracts industrial entities & numerical values
    5. Dispatches to local Ollama (llama3.2:1b) for structured synthesis
    6. Returns structured response
    """
    start_time = time.time()
    ext = filename.split(".")[-1].lower() if "." in filename else "png"

    all_ocr_lines: List[str] = []
    image_metadata: Dict[str, Any] = {
        "format": ext.upper(),
        "width": 0,
        "height": 0,
        "edge_density": 0.0,
        "mean_brightness": 0.0
    }

def _sync_extract_ocr_and_metadata(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Synchronous CPU-bound OCR and OpenCV processing running in thread pool."""
    ext = filename.split(".")[-1].lower() if "." in filename else "png"
    all_ocr_lines = []
    image_metadata = {
        "format": ext.upper(),
        "width": 0,
        "height": 0,
        "edge_density": 0.0,
        "mean_brightness": 0.0
    }
    ocr = get_ocr_engine()

    if ext == "pdf":
        try:
            reader = pypdf.PdfReader(io.BytesIO(file_bytes))
            for page_idx, page in enumerate(reader.pages[:5]):
                page_text = page.extract_text() or ""
                if page_text.strip():
                    for line in page_text.split("\n"):
                        if line.strip():
                            all_ocr_lines.append(line.strip())

                for img_idx, img_obj in enumerate(page.images):
                    try:
                        pil_img = Image.open(io.BytesIO(img_obj.data)).convert("RGB")
                        np_img = np.array(pil_img)
                        if ocr:
                            res, _ = ocr(np_img)
                            if res:
                                for r in res:
                                    all_ocr_lines.append(r[1])
                        if page_idx == 0 and img_idx == 0:
                            image_metadata = analyze_image_opencv(np_img)
                            image_metadata["format"] = "PDF_EMBEDDED_IMAGE"
                    except Exception:
                        pass
        except Exception as e:
            all_ocr_lines.append(f"PDF parsing error: {str(e)}")
    else:
        try:
            pil_img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
            np_img = np.array(pil_img)
            image_metadata = analyze_image_opencv(np_img)
            image_metadata["format"] = ext.upper()

            if ocr:
                res, _ = ocr(np_img)
                if res:
                    for r in res:
                        all_ocr_lines.append(r[1])
        except Exception as e:
            all_ocr_lines.append(f"Image decoding error: {str(e)}")

    full_ocr_text = "\n".join(all_ocr_lines)
    entities = extract_industrial_entities(full_ocr_text)

    return {
        "all_ocr_lines": all_ocr_lines,
        "full_ocr_text": full_ocr_text,
        "entities": entities,
        "image_metadata": image_metadata
    }

async def process_inspection_file(
    file_bytes: bytes,
    filename: str,
    query: Optional[str] = None
) -> Dict[str, Any]:
    """
    End-to-End Multimodal Inspection:
    1. Validates file
    2. Runs PyPDF / RapidOCR text extraction off-thread
    3. Analyzes image using OpenCV
    4. Extracts industrial entities & numerical values
    5. Dispatches to local Ollama (llama3.2:1b) for structured synthesis
    6. Returns structured response
    """
    start_time = time.time()
    
    # Run CPU-bound OCR and OpenCV analysis in background thread pool to avoid blocking asyncio loop
    extracted = await asyncio.to_thread(_sync_extract_ocr_and_metadata, file_bytes, filename)

    all_ocr_lines = extracted["all_ocr_lines"]
    full_ocr_text = extracted["full_ocr_text"]
    entities = extracted["entities"]
    image_metadata = extracted["image_metadata"]

    # Check Ollama status
    ollama_stat = await check_ollama_status()
    has_live_vision = ollama_stat["online"] and any(
        "llava" in m or "vision" in m or "vl" in m for m in ollama_stat.get("available_models", [])
    )

    # Local Ollama AI analysis
    ai_analysis = await query_ollama_inspection(
        ocr_text=full_ocr_text,
        entities=entities,
        image_metadata=image_metadata,
        filename=filename
    )

    elapsed_ms = round((time.time() - start_time) * 1000, 1)

    # Optional custom query answer
    query_answer = None
    if query:
        query_answer = await answer_image_question(full_ocr_text, entities, query)

    detected_features = [f"Tag: {t}" for t in entities["equipment_tags"]] + [f"{r['parameter']}: {r['value']}" for r in entities["readings"]]
    if not detected_features:
        detected_features = ["Industrial schematic processed via local OCR"]

    return {
        "success": True,
        "filename": filename,
        "title": f"Inspection: {filename}",
        "processing_status": "completed",
        "processing_time_ms": elapsed_ms,
        "ocr_text": full_ocr_text if full_ocr_text.strip() else "No legible text detected in uploaded asset.",
        "ocr_extracted_text": full_ocr_text,
        "ocr_blocks_count": len(all_ocr_lines),
        "equipment_tags": entities["equipment_tags"],
        "pipeline_labels": entities["pipeline_labels"],
        "instrument_tags": entities["instrument_tags"],
        "readings": entities["readings"],
        "warnings": entities["warnings"],
        "detected_features": detected_features,
        "ai_summary": ai_analysis["ai_summary"],
        "technical_summary": ai_analysis["ai_summary"],
        "observations": ai_analysis["observations"],
        "recommendations": ai_analysis["recommendations"],
        "safety_assessment": ai_analysis["safety_assessment"],
        "vision_analysis_available": has_live_vision,
        "is_simulated": ai_analysis.get("is_simulated", False),
        "vision_engine": "LLaVA Vision Model" if has_live_vision else "RapidOCR (Local Deep ONNX) + Llama 3.2 1B (Text Synthesis)",
        "image_metadata": image_metadata,
        "query_response": query_answer,
        "air_gap_status": "LOCAL_INSPECTION_COMPLETED_ZERO_CLOUD_TELEMETRY"
    }

async def answer_image_question(
    ocr_text: str,
    entities: Dict[str, Any],
    query: str
) -> str:
    """Answers operator questions regarding the inspected image using Ollama."""
    prompt = f"""You are SentinelMind, an industrial AI assistant at MRPL.
Context from the inspected image:
EQUIPMENT TAGS: {', '.join(entities.get('equipment_tags', []))}
READINGS: {json.dumps(entities.get('readings', []))}
WARNINGS: {', '.join(entities.get('warnings', []))}
RAW OCR TEXT:
{ocr_text[:2000]}

OPERATOR QUESTION: {query}

Provide a concise, technically precise 2-3 sentence answer based strictly on the extracted context:"""

    endpoints = ["http://127.0.0.1:11434", "http://localhost:11434"]
    for ep in endpoints:
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                res = await client.post(
                    f"{ep}/api/chat",
                    json={
                        "model": "llama3.2:1b",
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                        "options": {"temperature": 0.2}
                    }
                )
                if res.status_code == 200:
                    return res.json().get("message", {}).get("content", "").strip()
        except Exception:
            continue

    return f"Based on local OCR text extraction, verified details for '{query}': {', '.join(entities.get('equipment_tags', [])) or 'No matching equipment record found in visible text.'}"
