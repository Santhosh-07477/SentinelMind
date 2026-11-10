import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from typing import Optional
from pydantic import BaseModel

from app.security.auth import get_current_user
from app.core.config import STORAGE_DIR
from app.services.multimodal_service import process_inspection_file, answer_image_question, extract_industrial_entities
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/multimodal", tags=["Multimodal AI & Visual Inspection"])

DEMO_ASSETS_DIR = STORAGE_DIR / "demo_assets"

class ImageQuestionRequest(BaseModel):
    filename: str
    query: str
    ocr_context: Optional[str] = None

@router.get("/demo-list")
def list_demo_assets():
    """Returns the list of verified local demonstration technical assets."""
    return [
        {
            "id": "pid",
            "name": "sample_pid.png",
            "label": "Hydrocracker P&ID Schematic",
            "type": "Engineering P&ID Schematic",
            "preview_url": "/demo_assets/sample_pid.png",
            "description": "MRPL Hydrocracker Unit (HCU-2) First Stage Reactor Quench Piping & EDPV Interlock P&ID."
        },
        {
            "id": "thermal",
            "name": "flir_thermal.png",
            "label": "FLIR Thermography Scan",
            "type": "Infrared Thermogram",
            "preview_url": "/demo_assets/flir_thermal.png",
            "description": "FLIR T540 Infrared Survey of CDU-2 Column Preheater Flange Hot Spot (382.1 °C Delta-T)."
        },
        {
            "id": "gauge",
            "name": "pump_nameplate.png",
            "label": "Sulzer Pump Dial & Nameplate",
            "type": "Rotating Equipment & Dial",
            "preview_url": "/demo_assets/pump_nameplate.png",
            "description": "Sulzer MSD-II HVGO Charge Pump Nameplate Specifications & WIKA 36.8 bar(g) Dial Gauge."
        },
        {
            "id": "scanned_pdf",
            "name": "sample_scanned_doc.pdf",
            "label": "Scanned NDT Ultrasonic Report (PDF)",
            "type": "Scanned Document PDF",
            "preview_url": "/demo_assets/sample_scanned_doc.pdf",
            "description": "Ultrasonic thickness measurement grid report for hydrocarbon transfer header (API 570)."
        }
    ]

@router.get("/demo-image/{demo_type}")
def get_demo_image(demo_type: str):
    """Serves the actual binary demo asset file for preview and inspection."""
    file_map = {
        "pid": DEMO_ASSETS_DIR / "sample_pid.png",
        "thermal": DEMO_ASSETS_DIR / "flir_thermal.png",
        "gauge": DEMO_ASSETS_DIR / "pump_nameplate.png",
        "scanned_pdf": DEMO_ASSETS_DIR / "sample_scanned_doc.pdf"
    }

    target = file_map.get(demo_type)
    if not target or not target.exists():
        raise HTTPException(status_code=404, detail=f"Demo asset '{demo_type}' not found on server.")

    media_type = "application/pdf" if target.suffix == ".pdf" else "image/png"
    return FileResponse(target, media_type=media_type, filename=target.name)

@router.post("/inspect")
async def inspect_multimodal_asset(
    file: Optional[UploadFile] = File(None),
    demo_type: Optional[str] = Form(None),
    query: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """
    Primary Multimodal Inspection Endpoint:
    1. Validates uploaded image/PDF or loads selected demonstration asset.
    2. Runs local deep-learning OCR and OpenCV image property extraction.
    3. Synthesizes structured inspection findings with local Ollama (llama3.2:1b).
    """
    file_bytes = None
    filename = "inspection_asset.png"

    # Option A: Demo asset load
    if demo_type:
        file_map = {
            "pid": DEMO_ASSETS_DIR / "sample_pid.png",
            "thermal": DEMO_ASSETS_DIR / "flir_thermal.png",
            "gauge": DEMO_ASSETS_DIR / "pump_nameplate.png",
            "scanned_pdf": DEMO_ASSETS_DIR / "sample_scanned_doc.pdf"
        }
        target_demo = file_map.get(demo_type)
        if not target_demo or not target_demo.exists():
            raise HTTPException(status_code=404, detail=f"Demo asset '{demo_type}' does not exist on disk.")
        with open(target_demo, "rb") as f:
            file_bytes = f.read()
        filename = target_demo.name

    # Option B: Direct File Upload
    elif file:
        filename = file.filename
        ext = filename.split(".")[-1].lower() if "." in filename else "png"
        allowed_exts = ["png", "jpg", "jpeg", "webp", "pdf", "tiff", "bmp"]
        if ext not in allowed_exts:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file type .{ext}. Allowed formats: PNG, JPG, JPEG, WEBP, PDF, TIFF, BMP."
            )
        
        file_bytes = await file.read()
        if len(file_bytes) > 25 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File size exceeds maximum allowable limit of 25MB.")
    else:
        raise HTTPException(status_code=400, detail="Either a file upload or demo_type parameter must be provided.")

    # Save to storage for persistence and audit
    save_path = STORAGE_DIR / f"multimodal_{filename}"
    with open(save_path, "wb") as f:
        f.write(file_bytes)

    # Process file through multimodal service
    result = await process_inspection_file(file_bytes, filename, query=query)

    # Record audit log
    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="MULTIMODAL_INSPECTION",
        category="MODEL",
        severity="INFO",
        details=(
            f"Multimodal inspection completed for '{filename}'. "
            f"Extracted {len(result['equipment_tags'])} equipment tag(s), "
            f"{len(result['readings'])} reading(s). "
            f"Engine: {result['vision_engine']}. Cloud calls: 0."
        ),
        status="SUCCESS"
    )

    return result

# Backward compatibility alias for /process
@router.post("/process")
async def process_image_upload(
    file: Optional[UploadFile] = File(None),
    demo_type: Optional[str] = Form(None),
    query: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    return await inspect_multimodal_asset(file=file, demo_type=demo_type, query=query, current_user=current_user)

@router.post("/ask")
async def ask_image_question(
    req: ImageQuestionRequest, 
    current_user: dict = Depends(get_current_user)
):
    """Interactive question answering on previously inspected image or OCR text."""
    ocr_context = req.ocr_context or ""
    
    # If not passed in request, attempt reading saved file
    if not ocr_context:
        target_path = STORAGE_DIR / f"multimodal_{req.filename}"
        if target_path.exists():
            with open(target_path, "rb") as f:
                fb = f.read()
            quick_res = await process_inspection_file(fb, req.filename)
            ocr_context = quick_res.get("ocr_text", "")

    entities = extract_industrial_entities(ocr_context)
    answer = await answer_image_question(ocr_context, entities, req.query)

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="MULTIMODAL_QA",
        category="MODEL",
        severity="INFO",
        details=f"Multimodal QA for '{req.filename}': '{req.query[:60]}'. Local Ollama synthesis.",
        status="SUCCESS"
    )

    return {
        "filename": req.filename,
        "query": req.query,
        "answer": answer,
        "status": "COMPLETED"
    }
