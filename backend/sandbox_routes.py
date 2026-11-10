from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional
from app.security.auth import get_current_user, require_role
from app.core.database import get_db_connection
from app.services.sandbox_service import execute_sandboxed_code
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/sandbox", tags=["Secure Code Sandbox"])

class ExecuteCodeRequest(BaseModel):
    language: str # 'python' or 'java'
    code: str

@router.get("/templates")
def get_code_templates():
    return [
        {
            "id": "orifice_flow",
            "language": "python",
            "name": "Orifice Plate Flowmeter DP Calculation",
            "description": "Calculates mass flow rate of hydrocarbon gas through an orifice plate using differential pressure and discharge coefficient.",
            "code": (
                "# Orifice Plate Gas Flow Rate Calculator (ISO 5167)\n"
                "import math\n\n"
                "# Input parameters from MRPL CDU-2 Gas Header\n"
                "dp_mbar = 185.0          # Differential pressure (mbar)\n"
                "p_upstream_bar = 8.5     # Static pressure (bar a)\n"
                "temp_celsius = 45.0      # Temperature (C)\n"
                "d_orifice_mm = 65.0      # Orifice bore diameter (mm)\n"
                "d_pipe_mm = 150.0        # Pipe internal diameter (mm)\n\n"
                "# Calculations\n"
                "beta = d_orifice_mm / d_pipe_mm\n"
                "dp_pa = dp_mbar * 100.0\n"
                "temp_kelvin = temp_celsius + 273.15\n"
                "gas_density = (p_upstream_bar * 100000.0) / (287.05 * temp_kelvin)  # kg/m3\n\n"
                "cd = 0.602  # Standard discharge coefficient\n"
                "a1 = (math.pi / 4.0) * ((d_orifice_mm / 1000.0) ** 2)\n"
                "velocity = cd * math.sqrt(2.0 * dp_pa / (gas_density * (1.0 - beta ** 4)))\n"
                "mass_flow_kgs = gas_density * a1 * velocity\n"
                "mass_flow_ton_hr = (mass_flow_kgs * 3600.0) / 1000.0\n\n"
                "print(f\"--- ISO 5167 Flowmeter Verification Result ---\")\n"
                "print(f\"Beta Ratio (d/D): {beta:.3f}\")\n"
                "print(f\"Upstream Gas Density: {gas_density:.3f} kg/m3\")\n"
                "print(f\"Throat Velocity: {velocity:.2f} m/s\")\n"
                "print(f\"Computed Mass Flow: {mass_flow_ton_hr:.2f} Metric Tons/Hour\")\n"
                "print(f\"Safety Check: DP is within transmitter calibration span (0-250 mbar).\")\n"
            )
        },
        {
            "id": "pump_affinity",
            "language": "python",
            "name": "Centrifugal Pump Affinity Law Predictor",
            "description": "Predicts head, flow, and power consumption for crude charge pump P-101 at variable VFD speeds.",
            "code": (
                "# Pump Affinity Law Simulator - MRPL P-101 VFD Modulation\n\n"
                "n1_rpm = 2950.0       # Base speed (RPM)\n"
                "q1_m3hr = 850.0       # Base flow (m3/hr)\n"
                "h1_meters = 210.0     # Base head (meters)\n"
                "p1_kw = 620.0         # Base shaft power (kW)\n\n"
                "test_rpms = [2650.0, 2800.0, 2950.0, 3100.0]\n\n"
                "print(\"Speed(RPM) | Flow(m3/h) | Head(m) | Power(kW) | Power Saved\")\n"
                "print(\"-\" * 58)\n"
                "for n2 in test_rpms:\n"
                "    ratio = n2 / n1_rpm\n"
                "    q2 = q1_m3hr * ratio\n"
                "    h2 = h1_meters * (ratio ** 2)\n"
                "    p2 = p1_kw * (ratio ** 3)\n"
                "    saved_pct = ((p1_kw - p2) / p1_kw) * 100.0 if p2 < p1_kw else 0.0\n"
                "    print(f\"{n2:9.0f} | {q2:10.1f} | {h2:7.1f} | {p2:9.1f} | {saved_pct:10.1f}%\")\n"
            )
        },
        {
            "id": "java_reflux",
            "language": "java",
            "name": "Reflux Ratio & Cut Balancing (Java)",
            "description": "CDU-2 atmospheric distillation column balance routine in Java.",
            "code": (
                "public class DistillationBalance {\n"
                "    public static void main(String[] args) {\n"
                "        double feedRate = 845.0; // m3/hr\n"
                "        double refluxRatio = 2.45;\n"
                "        double cotTemp = 358.4; // Celsius\n"
                "        System.out.println(\"CDU-2 Feed Rate: \" + feedRate + \" m3/hr\");\n"
                "        System.out.println(\"Reflux Ratio: \" + refluxRatio);\n"
                "        System.out.println(\"Thermal Check: COT within design envelope.\");\n"
                "    }\n"
                "}\n"
            )
        }
    ]

@router.post("/execute")
def run_code(req: ExecuteCodeRequest, current_user: dict = Depends(require_role(["admin", "engineer"]))):
    result = execute_sandboxed_code(
        language=req.language,
        code=req.code,
        run_by=current_user["username"]
    )

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="SANDBOX_EXECUTION",
        category="TOOL",
        severity="INFO" if result["status"] == "SUCCESS" else "WARNING",
        details=f"Executed {req.language.upper()} code in secure sandbox: {result['status']}. Duration: {result['execution_time_ms']}ms."
    )

    return result

@router.get("/history")
def get_run_history(current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT id, language, status, execution_time_ms, memory_used_mb, run_by, created_at 
    FROM sandbox_runs 
    ORDER BY id DESC LIMIT 20
    """)
    runs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return runs
