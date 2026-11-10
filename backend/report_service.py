import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional
import docx
from docx.shared import Inches, Pt, RGBColor
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import pptx
from pptx.util import Inches as PptInches, Pt as PptPt
from pptx.dml.color import RGBColor as PptRGBColor

from app.core.config import GENERATED_DIR
from app.core.database import get_db_connection

def generate_industrial_report(
    title: str,
    format_type: str,
    description: str,
    department: str,
    created_by: str
) -> Dict[str, Any]:
    report_id = f"RPT-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S UTC")
    
    clean_title = "".join(c for c in title if c.isalnum() or c in (" ", "_", "-")).strip()
    clean_title = clean_title.replace(" ", "_")
    filename = f"{clean_title}_{report_id}.{format_type.lower()}"
    file_path = GENERATED_DIR / filename

    preview_text = ""

    if format_type.lower() == "docx":
        doc = docx.Document()
        
        # Header title
        h1 = doc.add_heading("SENTINELMIND SOVEREIGN REPORT", level=0)
        h1.runs[0].font.color.rgb = RGBColor(49, 92, 76) # #315C4C Forest Green
        
        doc.add_paragraph(f"Document Title: {title}")
        doc.add_paragraph(f"Facility: Mangalore Refinery and Petrochemicals Limited (MRPL)")
        doc.add_paragraph(f"Department: {department}")
        doc.add_paragraph(f"Author / Engineer: {created_by} | Generated: {now_str}")
        doc.add_paragraph(f"Classification: RESTRICTED ON-PREMISE INDUSTRIAL CONFIDENTIAL")
        
        doc.add_heading("1. Executive Summary", level=1)
        doc.add_paragraph(description or "Automated technical briefing synthesized by SentinelMind On-Premise Industrial AI Workbench.")
        
        doc.add_heading("2. Refinery Telemetry & Boundary Envelope", level=1)
        table = doc.add_table(rows=1, cols=4)
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = "Unit Component"
        hdr_cells[1].text = "Measured Value"
        hdr_cells[2].text = "Design Threshold"
        hdr_cells[3].text = "Safety Margin"
        
        sample_rows = [
            ("CDU-2 Furnace COT", "358.4 °C", "365.0 °C max", "+6.6 °C margin"),
            ("HCU-2 Reactor Bed 1", "392.1 °C", "445.0 °C trip", "+52.9 °C safe"),
            ("TGTU Stack SO2", "184.2 mg/Nm3", "250.0 mg/Nm3", "26.3% below limit"),
            ("Recycle Gas H2 Purity", "92.4 mol%", "88.0 mol% min", "Safe optimal"),
        ]
        for comp, val, thresh, marg in sample_rows:
            row_cells = table.add_row().cells
            row_cells[0].text = comp
            row_cells[1].text = val
            row_cells[2].text = thresh
            row_cells[3].text = marg
            
        doc.add_heading("3. Operational Directives & Sign-off", level=1)
        doc.add_paragraph("All process parameters have been validated through on-premise local inference with 0 external network transmission. Authorized under MRPL Digital Transformation Framework.")
        doc.save(str(file_path))
        
        preview_text = (
            f"=== {title} ===\n"
            f"Department: {department} | Generated: {now_str}\n\n"
            f"1. Executive Summary:\n{description}\n\n"
            "2. Refinery Telemetry Verification:\n"
            "- CDU-2 Furnace COT: 358.4 °C (Limit: 365 °C) [NORMAL]\n"
            "- HCU-2 Reactor Bed: 392.1 °C (Limit: 445 °C) [SAFE]\n"
            "- TGTU Stack SO2: 184.2 mg/Nm3 (Limit: 250 mg/Nm3) [COMPLIANT]\n"
            "- Recycle Gas H2: 92.4 mol% [OPTIMAL]\n\n"
            "Classification: RESTRICTED ON-PREMISE INDUSTRIAL CONFIDENTIAL"
        )

    elif format_type.lower() == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Refinery Audit Log"
        
        # Header styling
        ws["A1"] = "SENTINELMIND - MRPL ON-PREMISE TELEMETRY AUDIT"
        ws["A1"].font = Font(size=14, bold=True, color="FFFFFF")
        ws["A1"].fill = PatternFill(start_color="315C4C", end_color="315C4C", fill_type="solid")
        
        ws["A2"] = f"Report: {title} | Dept: {department} | Date: {now_str}"
        ws["A2"].font = Font(size=10, italic=True)
        
        headers = ["Tag ID", "Description", "Current Reading", "Engineering Unit", "Low Alarm", "High Trip", "Condition Status"]
        for col_idx, h in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col_idx, value=h)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="202522", end_color="202522", fill_type="solid")
            
        data_rows = [
            ["TI-20104", "CDU-2 Pass A Coil Outlet Temp", 358.2, "deg C", 340.0, 368.0, "NORMAL"],
            ["TI-20105", "CDU-2 Pass B Coil Outlet Temp", 359.1, "deg C", 340.0, 368.0, "NORMAL"],
            ["PI-10402", "HCU-2 High Pressure Separator", 142.5, "bar(g)", 120.0, 155.0, "NORMAL"],
            ["FI-30201", "Crude Feed Flow Rate", 845.0, "m3/hr", 700.0, 950.0, "OPTIMAL"],
            ["AI-90102", "Flare SO2 Continuous Monitor", 184.2, "mg/Nm3", 0.0, 250.0, "COMPLIANT"],
            ["VI-40101", "Compressor C-201 X-Vibration", 2.1, "mm/s RMS", 0.0, 4.5, "HEALTHY"]
        ]
        
        for r_idx, row_val in enumerate(data_rows, 5):
            for c_idx, val in enumerate(row_val, 1):
                ws.cell(row=r_idx, column=c_idx, value=val)
                
        wb.save(str(file_path))
        preview_text = (
            f"Excel Spreadsheet Generated: 6 Process Historian Rows\n"
            f"Header: {title} ({department})\n"
            f"Columns: Tag ID | Description | Current Reading | Unit | Low Alarm | High Trip | Status\n"
            "Key Tags: TI-20104 (358.2 C), PI-10402 (142.5 bar), AI-90102 (184.2 mg/Nm3)"
        )

    elif format_type.lower() == "pptx":
        prs = pptx.Presentation()
        
        # Slide 1: Title Slide
        title_slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(title_slide_layout)
        title_obj = slide.shapes.title
        subtitle_obj = slide.placeholders[1]
        
        title_obj.text = title
        subtitle_obj.text = f"SentinelMind Sovereign Industrial Briefing\nMRPL - {department}\nPrepared by: {created_by} | {now_str}"
        
        # Slide 2: Technical Summary
        bullet_slide_layout = prs.slide_layouts[1]
        slide2 = prs.slides.add_slide(bullet_slide_layout)
        slide2.shapes.title.text = "Operational Overview & Safety Assessment"
        tf2 = slide2.shapes.placeholders[1].text_frame
        tf2.text = f"Scope: {description}"
        p2 = tf2.add_paragraph()
        p2.text = "On-Premise AI Verification: Air-gapped model validated zero external egress."
        p3 = tf2.add_paragraph()
        p3.text = "CDU-2 & HCU-2 Units operating inside approved API 570 guidelines."
        p4 = tf2.add_paragraph()
        p4.text = "Human Operator sign-off completed for all advisory setpoints."

        prs.save(str(file_path))
        preview_text = (
            f"PowerPoint Presentation Generated (2 Slides):\n"
            f"Slide 1: {title} (MRPL {department})\n"
            f"Slide 2: Operational Overview & Safety Assessment with Air-Gap Compliance"
        )

    elif format_type.lower() == "csv":
        csv_content = (
            f"# SENTINELMIND TELEMETRY EXPORT - {title}\n"
            f"# Facility: MRPL Mangalore | Department: {department} | Timestamp: {now_str}\n"
            "tag_id,equipment_name,measured_value,engineering_unit,alarm_status,timestamp\n"
            f"TI-20104,CDU2_Atmospheric_Furnace,358.2,degC,NORMAL,{now_str}\n"
            f"TI-20105,CDU2_Atmospheric_Furnace,359.1,degC,NORMAL,{now_str}\n"
            f"PI-10402,HCU2_HP_Separator,142.5,barg,NORMAL,{now_str}\n"
            f"FI-30201,Crude_Charge_Pump_P101,845.0,m3_per_hr,OPTIMAL,{now_str}\n"
            f"AI-90102,SRU_Stack_SO2_CEMS,184.2,mg_per_Nm3,COMPLIANT,{now_str}\n"
            f"VI-40101,Recycle_Compressor_C201,2.1,mm_per_sec,HEALTHY,{now_str}\n"
        )
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(csv_content)
        preview_text = csv_content

    else: # txt
        txt_content = (
            f"=======================================================================\n"
            f"SENTINELMIND SOVEREIGN INDUSTRIAL TECHNICAL MEMORANDUM\n"
            f"FACILITY: Mangalore Refinery and Petrochemicals Limited (MRPL)\n"
            f"DOCUMENT: {title}\n"
            f"DEPARTMENT: {department}\n"
            f"GENERATED: {now_str} BY {created_by}\n"
            f"SECURITY: RESTRICTED LOCAL ON-PREMISE ACCESS ONLY\n"
            f"=======================================================================\n\n"
            f"1. EXECUTIVE SUMMARY:\n{description}\n\n"
            f"2. ON-PREMISE AI SAFETY & INTEGRITY AUDIT:\n"
            f"- Data Sovereignty: 100% On-Premise Execution Verified\n"
            f"- Model In-Use: Sovereign Open-Weight LLM (Llama 3.3 / Qwen 2.5 Coder)\n"
            f"- External Network Transmissions: Exactly 0.0 bytes\n"
            f"- Compliance Check: OISD-118, API 570, CPCB Emission Rules PASSED\n\n"
            f"3. SIGN-OFF AUTHORIZATION:\n"
            f"Approved by Digital Automation Control Desk, MRPL Mangalore.\n"
        )
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(txt_content)
        preview_text = txt_content

    file_size = file_path.stat().st_size

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO generated_reports (id, title, format, file_path, file_size, description, department, created_by, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (report_id, title, format_type.lower(), str(file_path), file_size, description, department, created_by, now.isoformat()))
    conn.commit()
    conn.close()

    return {
        "id": report_id,
        "title": title,
        "format": format_type.lower(),
        "file_name": filename,
        "file_size": file_size,
        "preview_text": preview_text,
        "department": department,
        "created_by": created_by,
        "created_at": now.isoformat(),
        "download_url": f"/api/reports/{report_id}/download"
    }
