import os
import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.database import init_db
from app.core.config import PROJECT_NAME, PROJECT_TAGLINE, TARGET_ORGANIZATION, PROBLEM_STATEMENT_ID
from app.api.auth_routes import router as auth_router
from app.api.dashboard_routes import router as dashboard_router
from app.api.workbench_routes import router as workbench_router
from app.api.document_routes import router as document_router
from app.api.multimodal_routes import router as multimodal_router
from app.api.agent_routes import router as agent_router
from app.api.sandbox_routes import router as sandbox_router
from app.api.report_routes import router as report_router
from app.api.audit_routes import router as audit_router
from app.api.user_routes import router as user_router
from app.api.settings_routes import router as settings_router
from app.api.ollama_routes import router as ollama_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite database and default seed records
    init_db()
    print("=" * 70)
    print(f"[*] {PROJECT_NAME} - Sovereign On-Premise Industrial AI Workbench")
    print(f"[*] Target: {TARGET_ORGANIZATION} | Problem: {PROBLEM_STATEMENT_ID}")
    print(f"[*] Tagline: {PROJECT_TAGLINE}")
    print("[*] Sovereignty: Zero External Cloud API Telemetry")
    print("=" * 70)
    yield
    print(f"[*] Shutting down {PROJECT_NAME} Sovereign Daemon.")

app = FastAPI(
    title=f"{PROJECT_NAME} - Sovereign AI Workbench",
    description=f"Sovereign On-Premise Agentic AI Workbench using Open-Weight Multimodal LLMs for Confidential Industrial Work ({TARGET_ORGANIZATION}).",
    version="2.4.0",
    lifespan=lifespan
)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:4173",
        "http://127.0.0.1:4173"
    ],
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:[0-9]+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register All Subsystem Routers
app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(workbench_router)
app.include_router(document_router)
app.include_router(multimodal_router)
app.include_router(agent_router)
app.include_router(sandbox_router)
app.include_router(report_router)
app.include_router(audit_router)
app.include_router(user_router)
app.include_router(settings_router)
app.include_router(ollama_router)

@app.get("/")
def root():
    return {
        "project": PROJECT_NAME,
        "tagline": PROJECT_TAGLINE,
        "organization": TARGET_ORGANIZATION,
        "problem_statement": PROBLEM_STATEMENT_ID,
        "status": "SOVEREIGN_ON_PREMISE_ONLINE",
        "api_documentation": "/docs",
        "external_api_calls": 0,
        "air_gapped": True
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
