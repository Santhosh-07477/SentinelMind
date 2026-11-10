import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
STORAGE_DIR = BASE_DIR / "storage"
GENERATED_DIR = BASE_DIR / "generated"
DATABASE_PATH = BASE_DIR / "sentinelmind.db"

# Ensure directories exist
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
GENERATED_DIR.mkdir(parents=True, exist_ok=True)

# Security and Sovereignty
PROJECT_NAME = "SentinelMind"
PROJECT_TAGLINE = "BRING AI TO THE DATA — NOT DATA TO AI."
TARGET_ORGANIZATION = "MRPL (Mangalore Refinery and Petrochemicals Limited)"
PROBLEM_STATEMENT_ID = "SIH26117"
SECRET_KEY = os.getenv("JWT_SECRET", "sentinelmind-sovereign-onpremise-industrial-2026-secret-key-sih26117")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 12  # 12 hours

# Local AI Configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
DEFAULT_MODEL = "llama3.2:1b"
EMBEDDING_MODEL = "nomic-embed-text:latest"

# Visual Theme Constants (Light Industrial Enterprise Palette)
THEME_PALETTE = {
    "primary_bg": "#F4F1EA",
    "sidebar": "#E8E2D7",
    "cards": "#FFFFFF",
    "primary_accent": "#315C4C",
    "secondary_accent": "#B47A48",
    "success": "#54866A",
    "main_text": "#252923",
    "secondary_text": "#77786F",
    "borders": "#DCD6CA",
    "buttons": "#315C4C",
    "hover_accent": "#244638"
}

# Accurate Infrastructure Indicators (No false claims)
AIR_GAP_METRICS = {
    "local_processing": True,
    "ollama_endpoint": OLLAMA_BASE_URL,
    "default_model": DEFAULT_MODEL,
    "external_api_calls": 0,
    "audit_logging_active": True,
    "sandbox_isolation": "Restricted-AST / In-Memory",
    "network_isolation": "Configured (127.0.0.1 Loopback bound, unverified physical air-gap)",
    "sovereignty_level": "On-Premise Industrial Local"
}
