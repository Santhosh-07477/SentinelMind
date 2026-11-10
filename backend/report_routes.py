from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
from app.security.auth import get_current_user, require_role
from app.core.database import get_db_connection
from app.services.report_service import generate_industrial_report
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/reports", tags=["Output Generation"])

class GenerateReportRequest(BaseModel):
    title: str
    format: str # 'docx', 'xlsx', 'pptx', 'txt', 'csv'
    description: str
    department: Optional[str] = "Process Engineering (MRPL CDU-2)"

@router.get("")
def list_reports(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, title, format, file_path, file_size, description, department, created_by, created_at 
    FROM generated_reports 
    ORDER BY created_at DESC
    """)
    reports = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return reports

@router.post("/generate")
def create_report(req: GenerateReportRequest, current_user: dict = Depends(require_role(["admin", "engineer"]))):
    result = generate_industrial_report(
        title=req.title,
        format_type=req.format,
        description=req.description,
        department=req.department or "Refinery Operations",
        created_by=current_user["username"]
    )

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="REPORT_GENERATED",
        category="TOOL",
        severity="INFO",
        details=f"Generated industrial report '{req.title}' ({req.format.upper()}) for department '{req.department}'."
    )

    return result

@router.get("/{report_id}/download")
def download_report(report_id: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM generated_reports WHERE id = ?", (report_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Report not found")

    file_path = Path(row["file_path"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Physical report file not found on local storage")

    media_types = {
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "csv": "text/csv",
        "txt": "text/plain"
    }
    media_type = media_types.get(row["format"].lower(), "application/octet-stream")

    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type=media_type
    )
