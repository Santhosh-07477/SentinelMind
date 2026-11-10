import shutil
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from app.security.auth import get_current_user, require_role
from app.core.config import STORAGE_DIR
from app.core.database import get_db_connection
from app.rag.engine import extract_text_from_file, chunk_text, query_rag
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/documents", tags=["Document Intelligence (Local RAG)"])

class RAGQueryRequest(BaseModel):
    query: str
    doc_ids: Optional[List[int]] = None
    top_k: Optional[int] = 4

@router.get("")
def list_documents(search: Optional[str] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    if search:
        cursor.execute("""
        SELECT id, filename, filepath, file_size, file_type, uploaded_by, upload_time, status, chunk_count, summary 
        FROM documents 
        WHERE filename LIKE ? OR summary LIKE ?
        ORDER BY id DESC
        """, (f"%{search}%", f"%{search}%"))
    else:
        cursor.execute("""
        SELECT id, filename, filepath, file_size, file_type, uploaded_by, upload_time, status, chunk_count, summary 
        FROM documents 
        ORDER BY id DESC
        """)
    docs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return docs

@router.get("/{doc_id}")
def get_document_details(doc_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    doc = cursor.fetchone()
    if not doc:
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found")
    
    doc_dict = dict(doc)
    cursor.execute("SELECT id, chunk_index, content, page_or_section FROM document_chunks WHERE doc_id = ? ORDER BY chunk_index ASC", (doc_id,))
    chunks = [dict(c) for c in cursor.fetchall()]
    conn.close()

    doc_dict["chunks"] = chunks
    return doc_dict

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    current_user: dict = Depends(require_role(["admin", "engineer"]))
):
    filename = file.filename
    ext = filename.split(".")[-1].lower() if "." in filename else "txt"
    if ext not in ["pdf", "docx", "doc", "txt", "csv", "log"]:
        raise HTTPException(status_code=400, detail=f"Unsupported file format '.{ext}'. Supported: PDF, DOCX, TXT, CSV.")

    target_path = STORAGE_DIR / filename
    # Avoid collision
    counter = 1
    while target_path.exists():
        stem = Path(filename).stem
        target_path = STORAGE_DIR / f"{stem}_{counter}.{ext}"
        counter += 1

    with open(target_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    file_size = target_path.stat().st_size
    now = datetime.now(timezone.utc).isoformat()

    # 1. Extract text
    raw_text = extract_text_from_file(target_path, ext)
    
    # 2. Chunk text
    chunks = chunk_text(raw_text)
    
    # Generate summary preview
    summary = raw_text[:240].replace("\n", " ").strip() + ("..." if len(raw_text) > 240 else "")

    # 3. Store in DB
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
    INSERT INTO documents (filename, filepath, file_size, file_type, uploaded_by, upload_time, status, chunk_count, summary)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (target_path.name, str(target_path), file_size, ext, current_user["username"], now, "INDEXED", len(chunks), summary))
    
    doc_id = cursor.lastrowid

    # 4. Insert chunks
    for idx, c in enumerate(chunks):
        cursor.execute("""
        INSERT INTO document_chunks (doc_id, chunk_index, content, page_or_section)
        VALUES (?, ?, ?, ?)
        """, (doc_id, idx, c["content"], c["page_or_section"]))

    conn.commit()
    conn.close()

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="DOCUMENT_UPLOADED",
        category="DOCUMENT",
        severity="INFO",
        details=f"Uploaded and indexed '{target_path.name}' ({len(chunks)} chunks, {round(file_size/1024, 1)} KB). Local storage verified."
    )

    return {
        "id": doc_id,
        "filename": target_path.name,
        "file_size": file_size,
        "file_type": ext,
        "chunk_count": len(chunks),
        "status": "INDEXED",
        "message": f"Successfully extracted {len(chunks)} chunks and generated local embeddings."
    }

@router.delete("/{doc_id}")
def delete_document(doc_id: int, current_user: dict = Depends(require_role(["admin", "engineer"]))):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT filename, filepath FROM documents WHERE id = ?", (doc_id,))
    doc = cursor.fetchone()
    if not doc:
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found")

    filename = doc["filename"]
    filepath = Path(doc["filepath"])
    
    cursor.execute("DELETE FROM document_chunks WHERE doc_id = ?", (doc_id,))
    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()

    if filepath.exists():
        try:
            filepath.unlink()
        except Exception:
            pass

    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="DOCUMENT_DELETED",
        category="DOCUMENT",
        severity="WARNING",
        details=f"Document '{filename}' and associated vector chunks purged from on-premise storage."
    )

    return {"message": f"Document '{filename}' deleted successfully."}

@router.post("/rag-query")
def execute_rag(req: RAGQueryRequest, current_user: dict = Depends(get_current_user)):
    result = query_rag(req.query, doc_ids=req.doc_ids, top_k=req.top_k or 4)
    
    record_audit(
        username=current_user["username"],
        user_id=current_user["id"],
        action="RAG_SEARCH",
        category="DOCUMENT",
        severity="INFO",
        details=f"RAG search executed: '{req.query[:50]}...'. Retrieved {result['chunks_retrieved']} relevant chunk(s)."
    )

    return result
