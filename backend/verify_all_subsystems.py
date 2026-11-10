import asyncio
import httpx
from main import app
from app.core.database import init_db

async def run_tests():
    print("[1] Initializing database...")
    init_db()
    
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        print("[2] Testing Root Endpoint...")
        r = await client.get("/")
        assert r.status_code == 200, f"Root failed: {r.text}"
        print(f"    ✓ Root: {r.json()['project']} - {r.json()['status']}")

        print("[3] Testing Updated Demonstration Accounts (Santhosh, Sahana, Jack)...")
        # Admin (Santhosh)
        r_admin = await client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
        assert r_admin.status_code == 200, f"Admin login failed: {r_admin.text}"
        admin_data = r_admin.json()["user"]
        assert admin_data["full_name"] == "Santhosh", f"Expected Santhosh, got {admin_data['full_name']}"
        assert admin_data["role"] == "admin"
        admin_token = r_admin.json()["access_token"]
        print(f"    ✓ Admin Login: {admin_data['full_name']} (role: {admin_data['role']}) - Full Administrative Access")

        # Engineer (Sahana)
        r_eng = await client.post("/api/auth/login", json={"username": "engineer", "password": "engineer123"})
        assert r_eng.status_code == 200, f"Engineer login failed: {r_eng.text}"
        eng_data = r_eng.json()["user"]
        assert eng_data["full_name"] == "Sahana", f"Expected Sahana, got {eng_data['full_name']}"
        assert eng_data["role"] == "engineer"
        eng_token = r_eng.json()["access_token"]
        print(f"    ✓ Engineer Login: {eng_data['full_name']} (role: {eng_data['role']}) - Employee / Engineer")

        # Viewer (Jack)
        r_view = await client.post("/api/auth/login", json={"username": "viewer", "password": "viewer123"})
        assert r_view.status_code == 200, f"Viewer login failed: {r_view.text}"
        view_data = r_view.json()["user"]
        assert view_data["full_name"] == "Jack", f"Expected Jack, got {view_data['full_name']}"
        assert view_data["role"] == "viewer"
        view_token = r_view.json()["access_token"]
        print(f"    ✓ Viewer Login: {view_data['full_name']} (role: {view_data['role']}) - User / Viewer")

        headers_admin = {"Authorization": f"Bearer {admin_token}"}
        headers_eng = {"Authorization": f"Bearer {eng_token}"}
        headers_view = {"Authorization": f"Bearer {view_token}"}

        print("[4] Testing Real Local Ollama Connection & Status (GET /api/ollama/status)...")
        r_ollama_status = await client.get("/api/ollama/status")
        assert r_ollama_status.status_code == 200, f"Ollama status failed: {r_ollama_status.text}"
        o_status = r_ollama_status.json()
        print(f"    ✓ Ollama Status: {o_status['status']} (Online: {o_status['online']})")
        print(f"    ✓ Endpoint: {o_status['endpoint']}")
        print(f"    ✓ Default Model: {o_status['default_model']}")
        print(f"    ✓ Installed Models: {[m['name'] for m in o_status.get('installed_models', [])]}")
        assert o_status["online"] == True, "Local Ollama at http://localhost:11434 must be online!"
        assert o_status["target_model_installed"] == True, "Model llama3.2:1b must be installed!"

        print("[5] Testing Real Local Ollama Chat Endpoint (POST /api/ollama/chat)...")
        r_ollama_chat = await client.post("/api/ollama/chat", json={
            "prompt": "What is MRPL in Mangalore in one short sentence?",
            "model": "llama3.2:1b"
        }, headers=headers_eng)
        assert r_ollama_chat.status_code == 200, f"Ollama chat failed: {r_ollama_chat.text}"
        chat_resp = r_ollama_chat.json()
        assert chat_resp["is_simulated"] == False, "Must be real inference (not simulated)!"
        assert chat_resp["model_used"] == "llama3.2:1b"
        print(f"    ✓ Real Response: {chat_resp['response'].strip()}")
        print(f"    ✓ Latency: {chat_resp['latency_ms']}ms (Simulated: {chat_resp['is_simulated']})")

        print("[6] Testing Main Dashboard Summary...")
        r_dash = await client.get("/api/dashboard/summary", headers=headers_admin)
        assert r_dash.status_code == 200, f"Dashboard failed: {r_dash.text}"
        stats = r_dash.json()["stats"]
        banner = r_dash.json()["sovereign_banner"]
        print(f"    ✓ Local Processing: {banner['local_processing']}")
        print(f"    ✓ Network Isolation: {banner['network_isolation']}")
        print(f"    ✓ Status: {stats['security_status']}")

        print("[7] Testing AI Workbench Model Router & Real Local Inference...")
        r_chat = await client.post("/api/workbench/chat", json={
            "prompt": "State the standard operating range for refinery furnace draft pressure.",
            "model": "llama3.2:1b"
        }, headers=headers_eng)
        assert r_chat.status_code == 200, f"Workbench chat failed: {r_chat.text}"
        wb_data = r_chat.json()
        print(f"    ✓ Workbench Model Used: {wb_data['model_used']}")
        print(f"    ✓ Real Inference Confirmed: {wb_data['metadata']['sovereign_status']}")
        print(f"    ✓ Output: {wb_data['response'][:90]}...")

        print("[8] Testing Document Intelligence & Local RAG Retrieval...")
        r_rag = await client.post("/api/documents/rag-query", json={
            "query": "emergency depressurization EDPV rate and hydrogen quench",
            "top_k": 3
        }, headers=headers_eng)
        assert r_rag.status_code == 200, f"RAG failed: {r_rag.text}"
        rag_data = r_rag.json()
        print(f"    ✓ Retrieved Chunks: {rag_data['chunks_retrieved']}, Sources: {rag_data['source_count']}")
        print(f"    ✓ Citation 1: {rag_data['citations'][0]['document_name']} ({rag_data['citations'][0]['relevance_score']}%)")

        print("[9] Testing Multimodal Vision & OCR Processing...")
        files = {"file": ("test_pid_schematic.png", b"sample_png_bytes", "image/png")}
        r_multi = await client.post("/api/multimodal/process", files=files, headers=headers_eng)
        assert r_multi.status_code == 200, f"Multimodal failed: {r_multi.text}"
        print(f"    ✓ Features Detected: {len(r_multi.json()['detected_features'])}")

        print("[10] Testing Agentic AI Orchestrator & Human Approval Gate...")
        r_agent = await client.post("/api/agents/tasks", json={
            "agent_id": "doc_analysis_agent",
            "task_title": "HCU-2 Quench Valve Calibration Advisory",
            "description": "Propose advisory setpoints for quench valves XV-204 to XV-208.",
            "priority": "HIGH",
            "tools": ["local_rag_search", "dcs_parameter_advisory"]
        }, headers=headers_eng)
        assert r_agent.status_code == 200, f"Agent dispatch failed: {r_agent.text}"
        task_data = r_agent.json()
        task_id = task_data["id"]
        assert task_data["status"] == "WAITING_FOR_APPROVAL"
        print(f"    ✓ Task {task_id} paused for Human Operator Approval")

        # Approve task
        r_app = await client.post(f"/api/agents/tasks/{task_id}/decision", json={"decision": True}, headers=headers_eng)
        assert r_app.status_code == 200
        assert r_app.json()["status"] == "COMPLETED"
        print(f"    ✓ Sahana (Engineer) Approved! Final Status: COMPLETED")

        print("[11] Testing Secure Code Sandbox (AST Security Inspection)...")
        safe_code = "print(f'Computed Enthalpy: {sum([12.5, 34.2, 55.1]):.2f} kJ/kg')"
        r_code = await client.post("/api/sandbox/execute", json={"language": "python", "code": safe_code}, headers=headers_eng)
        assert r_code.status_code == 200
        print(f"    ✓ Safe Execution: {r_code.json()['status']} -> {r_code.json()['output'].strip()}")

        unsafe_code = "import os\nos.system('dir')"
        r_unsafe = await client.post("/api/sandbox/execute", json={"language": "python", "code": unsafe_code}, headers=headers_eng)
        assert r_unsafe.status_code == 200
        assert r_unsafe.json()["status"] == "BLOCKED"
        print(f"    ✓ AST Block Confirmed: {r_unsafe.json()['security_status']}")

        print("[12] Testing User Management & RBAC Permissions Enforcement...")
        r_users = await client.get("/api/users", headers=headers_admin)
        assert r_users.status_code == 200
        user_list = r_users.json()
        print(f"    ✓ Admin Santhosh access granted: {len(user_list)} operators listed")
        user_names = [u["full_name"] for u in user_list]
        assert "Santhosh" in user_names and "Sahana" in user_names and "Jack" in user_names

        r_eng_forbidden = await client.get("/api/users", headers=headers_eng)
        assert r_eng_forbidden.status_code == 403
        print(f"    ✓ RBAC Enforced: Employee Sahana blocked from user administration (HTTP 403)")

        r_view_forbidden = await client.get("/api/users", headers=headers_view)
        assert r_view_forbidden.status_code == 403
        print(f"    ✓ RBAC Enforced: User Jack blocked from user administration (HTTP 403)")

        print("\n==========================================================================")
        print(">>> ALL 12 INTEGRATION TESTS (INCLUDING REAL OLLAMA & USERS) PASSED! <<<")
        print("==========================================================================")

if __name__ == "__main__":
    asyncio.run(run_tests())
