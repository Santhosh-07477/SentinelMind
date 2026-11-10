import sqlite3
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from app.core.config import DATABASE_PATH

def get_db_connection():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password: str) -> str:
    # Deterministic salted SHA-256 for sovereign on-premise demonstration
    salt = "mrpl_sentinelmind_salt_2026"
    return hashlib.sha256((salt + password).encode('utf-8')).hexdigest()

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        department TEXT NOT NULL,
        created_at TEXT NOT NULL,
        is_active INTEGER DEFAULT 1
    )
    """)

    # Audit Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        user_id INTEGER,
        username TEXT NOT NULL,
        action TEXT NOT NULL,
        category TEXT NOT NULL,
        severity TEXT NOT NULL,
        details TEXT NOT NULL,
        ip_address TEXT DEFAULT '127.0.0.1 (Localhost)',
        status TEXT DEFAULT 'SUCCESS'
    )
    """)

    # Documents Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        filepath TEXT NOT NULL,
        file_size INTEGER NOT NULL,
        file_type TEXT NOT NULL,
        uploaded_by TEXT NOT NULL,
        upload_time TEXT NOT NULL,
        status TEXT NOT NULL,
        chunk_count INTEGER DEFAULT 0,
        summary TEXT
    )
    """)

    # Document Chunks Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS document_chunks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doc_id INTEGER NOT NULL,
        chunk_index INTEGER NOT NULL,
        content TEXT NOT NULL,
        page_or_section TEXT,
        FOREIGN KEY (doc_id) REFERENCES documents (id) ON DELETE CASCADE
    )
    """)

    # Conversations Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        user_id INTEGER,
        username TEXT NOT NULL,
        model TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # Chat Messages Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id TEXT NOT NULL,
        sender TEXT NOT NULL,
        content TEXT NOT NULL,
        model TEXT,
        metadata_json TEXT,
        created_at TEXT NOT NULL,
        FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
    )
    """)

    # Agent Tasks Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_tasks (
        id TEXT PRIMARY KEY,
        agent_name TEXT NOT NULL,
        task_title TEXT NOT NULL,
        description TEXT NOT NULL,
        priority TEXT NOT NULL,
        tools_json TEXT NOT NULL,
        status TEXT NOT NULL,
        current_step TEXT NOT NULL,
        result_json TEXT,
        approval_status TEXT DEFAULT 'NOT_REQUIRED',
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """)

    # Agent Steps Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_steps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id TEXT NOT NULL,
        step_name TEXT NOT NULL,
        status TEXT NOT NULL,
        log_output TEXT,
        requires_approval INTEGER DEFAULT 0,
        approval_granted INTEGER DEFAULT 0,
        timestamp TEXT NOT NULL,
        FOREIGN KEY (task_id) REFERENCES agent_tasks (id) ON DELETE CASCADE
    )
    """)

    # Code Sandbox Runs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sandbox_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        language TEXT NOT NULL,
        code TEXT NOT NULL,
        status TEXT NOT NULL,
        output TEXT,
        error_output TEXT,
        execution_time_ms REAL,
        memory_used_mb REAL,
        run_by TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)

    # Generated Reports Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS generated_reports (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        format TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_size INTEGER NOT NULL,
        description TEXT,
        department TEXT,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)

    # System Settings Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """)

    # Seed Initial Users if empty
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        now = datetime.now(timezone.utc).isoformat()
        users = [
            ("admin", hash_password("admin123"), "Santhosh", "admin", "Industrial AI & Cybersecurity", now, 1),
            ("engineer", hash_password("engineer123"), "Sahana", "engineer", "Process Engineering (MRPL CDU-2)", now, 1),
            ("viewer", hash_password("viewer123"), "Jack", "viewer", "Safety & Environmental Compliance", now, 1),
        ]
        cursor.executemany("""
        INSERT INTO users (username, password_hash, full_name, role, department, created_at, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, users)
    else:
        # Enforce display names for demonstration accounts
        cursor.execute("UPDATE users SET full_name = 'Santhosh' WHERE username = 'admin'")
        cursor.execute("UPDATE users SET full_name = 'Sahana' WHERE username = 'engineer'")
        cursor.execute("UPDATE users SET full_name = 'Jack' WHERE username = 'viewer'")

    # Seed Initial Settings if empty
    cursor.execute("SELECT COUNT(*) FROM system_settings")
    if cursor.fetchone()[0] == 0:
        settings = [
            ("ollama_url", "http://localhost:11434"),
            ("default_model", "llama3.2:1b"),
            ("embedding_model", "nomic-embed-text:latest"),
            ("air_gap_enforced", "true"),
            ("max_context_window", "8192"),
            ("require_human_approval_valve_adjust", "true"),
            ("auto_archive_audit_days", "365"),
            ("sandbox_memory_limit_mb", "512"),
            ("sandbox_timeout_seconds", "10")
        ]
        cursor.executemany("INSERT INTO system_settings (key, value) VALUES (?, ?)", settings)
    else:
        cursor.execute("UPDATE system_settings SET value = 'llama3.2:1b' WHERE key = 'default_model'")

    # Seed Sample Documents if empty
    cursor.execute("SELECT COUNT(*) FROM documents")
    if cursor.fetchone()[0] == 0:
        now = datetime.now(timezone.utc).isoformat()
        sample_docs = [
            (
                "MRPL_SOP_Hydrocracker_Emergency_Shutdown_Rev4.pdf",
                "storage/MRPL_SOP_Hydrocracker_Emergency_Shutdown_Rev4.pdf",
                1284000,
                "pdf",
                "admin",
                now,
                "INDEXED",
                4,
                "Standard Operating Procedure for emergency depressurization, quench valve interlocks, and hydrogen loop isolation at MRPL Hydrocracker Unit (HCU-2)."
            ),
            (
                "MRPL_CDU2_Atmospheric_Furnace_Operating_Guide.docx",
                "storage/MRPL_CDU2_Atmospheric_Furnace_Operating_Guide.docx",
                845000,
                "docx",
                "engineer",
                now,
                "INDEXED",
                3,
                "Comprehensive operating limits for Crude Distillation Unit 2 furnace coil outlet temperatures (COT: 365°C max), burner management, and draft pressure."
            ),
            (
                "Refinery_Environmental_Compliance_AirQuality_2026.txt",
                "storage/Refinery_Environmental_Compliance_AirQuality_2026.txt",
                124000,
                "txt",
                "viewer",
                now,
                "INDEXED",
                2,
                "Continuous Emission Monitoring System (CEMS) threshold guidelines for SO2, NOx, and particulate matter under CPCB & KSPCB refinery mandates."
            ),
            (
                "Piping_Corrosion_Ultrasonic_Inspection_Log.csv",
                "storage/Piping_Corrosion_Ultrasonic_Inspection_Log.csv",
                45000,
                "csv",
                "engineer",
                now,
                "INDEXED",
                2,
                "Ultrasonic thickness gauging records across 48 critical TMLs (Thickness Measurement Locations) on Vacuum Gas Oil (VGO) transfer piping."
            )
        ]
        cursor.executemany("""
        INSERT INTO documents (filename, filepath, file_size, file_type, uploaded_by, upload_time, status, chunk_count, summary)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, sample_docs)

        # Seed Chunks for Hydrocracker SOP
        chunks = [
            (
                1, 0,
                "SECTION 4.1: EMERGENCY DEPRESSURIZATION OF HIGH-PRESSURE LOOP\n"
                "In case of thermal runaway in HCU-2 reactor bed exceeding temperature delta of 15°C/minute or skin thermocouple reading > 445°C:\n"
                "1. Actuate Emergency Depressurization Valve (EDPV-101A/B) from DCS Console 4 or field push button PB-402.\n"
                "2. Depressurization rate must target 21 bar/minute to flare header without violating minimum design metal temperature (MDMT) of -29°C.\n"
                "3. Hydrogen recycle compressor (C-201) must trip automatically within 3 seconds of EDPV actuation.\n"
                "4. Quench gas valves XV-204 through XV-208 must fully stroke OPEN to flood reactor catalyst beds with cold treat gas.",
                "Section 4.1, Page 12"
            ),
            (
                1, 1,
                "SECTION 4.2: LOSS OF RECYCLE HYDROGEN FLOW\n"
                "Upon recycle compressor trip or total hydrogen gas failure:\n"
                "1. Cut furnace firing immediately to pilot burners only.\n"
                "2. Ramp feed pump P-101 flow to minimum 25% circulation to prevent coking of reactor internal distribution trays.\n"
                "3. Monitor bed delta-T continuously. If temperature does not stabilize within 90 seconds, initiate Section 4.1 Emergency Depressurization.",
                "Section 4.2, Page 14"
            ),
            (
                2, 0,
                "CDU-2 FURNACE FIRING LIMITS AND PERMISSIBLE OPERATING ENVELOPE\n"
                "Coil Outlet Temperature (COT) Normal: 355°C - 362°C. Absolute High Trip: 368°C.\n"
                "Tube metal skin temperatures (TMT) must never exceed 540°C on convection or radiant passes.\n"
                "Draft pressure at furnace arch should maintain negative -2.5 mm H2O to prevent positive pressure flame impingement.\n"
                "Combustion excess O2 target: 2.2% to 3.0% at convection entrance.",
                "Operating Window, Section 2"
            ),
            (
                3, 0,
                "ENVIRONMENTAL MANDATE: REFINERY SULFUR RECOVERY & FLARE EMISSIONS\n"
                "Under revised KSPCB & CPCB industrial norms for Mangalore Refinery coastal zone:\n"
                "1. Sulfur Recovery Unit (SRU) overall recovery efficiency must stay above 99.6%.\n"
                "2. Tail Gas Treatment Unit (TGTU) stack SO2 concentration must not exceed 250 mg/Nm3 on 24-hour average.\n"
                "3. Flaring events lasting longer than 15 minutes require automated root-cause incident logging and intimation to state control cell.",
                "Regulatory Annex 1"
            )
        ]
        cursor.executemany("""
        INSERT INTO document_chunks (doc_id, chunk_index, content, page_or_section)
        VALUES (?, ?, ?, ?)
        """, chunks)

    # Seed Sample Audit Logs if empty
    cursor.execute("SELECT COUNT(*) FROM audit_logs")
    if cursor.fetchone()[0] == 0:
        now = datetime.now(timezone.utc).isoformat()
        sample_logs = [
            (now, 1, "admin", "SYSTEM_STARTUP", "SYSTEM", "INFO", "SentinelMind sovereign workbench initialized in full on-premise mode. Zero external socket bindings.", "127.0.0.1", "SUCCESS"),
            (now, 1, "admin", "AIR_GAP_VERIFICATION", "SECURITY", "COMPLIANCE", "Network monitoring verified: 0 outbound cloud packets. Local-only inference enabled.", "127.0.0.1", "SUCCESS"),
            (now, 2, "engineer", "DOCUMENT_INDEX", "DOCUMENT", "INFO", "Indexed MRPL_SOP_Hydrocracker_Emergency_Shutdown_Rev4.pdf (4 chunks, local TF-IDF vector embeddings).", "127.0.0.1", "SUCCESS"),
            (now, 2, "engineer", "AGENT_DISPATCH", "AGENT", "INFO", "Dispatched Document Analysis Agent for HCU-2 SOP safety limit extraction.", "127.0.0.1", "SUCCESS"),
            (now, 1, "admin", "APPROVAL_GRANTED", "APPROVAL", "WARNING", "Human operator Santhosh (Admin) APPROVED agent recommendation for DCS valve parameter advisory.", "127.0.0.1", "SUCCESS"),
            (now, 3, "viewer", "REPORT_DOWNLOAD", "DOCUMENT", "INFO", "Viewer Jack accessed Environmental Compliance Audit Summary (.docx).", "127.0.0.1", "SUCCESS")
        ]
        cursor.executemany("""
        INSERT INTO audit_logs (timestamp, user_id, username, action, category, severity, details, ip_address, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, sample_logs)

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
