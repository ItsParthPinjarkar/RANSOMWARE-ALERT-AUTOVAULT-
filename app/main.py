import json
import logging
import os
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

_ROOT_DIR = Path(__file__).resolve().parent.parent
_AGENT_DIR = _ROOT_DIR / "agent"
if str(_AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(_AGENT_DIR))

from agent.brain import ThreatBrain  # noqa: E402
from agent.security_utils import calculate_file_entropy_safe, resolve_safe_path  # noqa: E402
from agent.watchdog_monitor import SUSPICIOUS_EXTENSIONS  # noqa: E402
from app.generation.citation_validator import generate_grounded_answer
from app.ingestion.chunker import chunk_text
from app.models.schemas import (
    DocumentUpload,
    FolderScanRequest,
    FolderScanResponse,
    GroundedAnswerRequest,
    GroundedAnswerResponse,
    HealthCheckResponse,
    SearchQuery,
    SearchResultChunk,
    SystemLogEntry,
    ThreatAnalyzeRequest,
    ThreatAnalyzeResponse,
    Workspace,
    WorkspaceCreate,
)
from app.observability.logger import logger_instance
from app.retrieval.hybrid_reranker import HybridRetriever

logger = logging.getLogger("autovault.api")

app = FastAPI(
    title="AutoVault Security & Evaluation API",
    description="Real-time behavioral ransomware detection, workspace entropy scanner, and grounded SecOps playbook API",
    version="0.2.0",
)

threat_brain = ThreatBrain()

# Restrict CORS to configured local origins (do not combine '*' with allow_credentials=True)
_raw_origins = os.environ.get(
    "ALLOWED_ORIGINS",
    "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error": {"code": exc.status_code, "message": str(exc.detail)},
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    safe_errors = jsonable_encoder(exc.errors())
    return JSONResponse(
        status_code=422,
        content={
            "detail": safe_errors,
            "error": {
                "code": 422,
                "message": "Request validation failed",
                "details": safe_errors,
            },
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled API error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "error": {"code": 500, "message": "Internal server error"},
        },
    )


# Global in-memory storage
workspaces_db: Dict[str, Workspace] = {}
retriever = HybridRetriever()

# Initialize default workspace
default_ws = Workspace(
    id="ws_default",
    name="Company Policies",
    description="Default company policies workspace",
)
workspaces_db[default_ws.id] = default_ws

# Seed default documents for immediate testing
sample_text_1 = """
Employees can work remotely up to 3 days per week with manager approval.
Remote work requests must be submitted through the HR portal at least 2 weeks in advance.
Security policy requires all remote connections to use the company corporate VPN with multi-factor authentication.
"""
sample_text_2 = """
Annual paid time off (PTO) accrual rate is 20 days per year for full-time employees.
Unused PTO up to 5 days can be rolled over to the next calendar year.
Sick leave requests should be logged into the HR portal on the day of absence.
"""
chunks_1 = chunk_text(sample_text_1, "doc_hr_1", default_ws.id, "employee_handbook.pdf")
chunks_2 = chunk_text(sample_text_2, "doc_hr_2", default_ws.id, "hr_faq.md")
retriever.index_chunks(chunks_1 + chunks_2)

# Initialize SecOps playbook workspace for cybersecurity & MITRE T1486 ransomware workflows
secops_ws = Workspace(
    id="ws_secops",
    name="AutoVault SecOps Playbooks",
    description="NIST/MITRE T1486 ransomware containment, entropy triage, and reversible snapshot runbooks",
)
workspaces_db[secops_ws.id] = secops_ws

sec_playbook_1 = """
MITRE ATT&CK T1486 (Data Encrypted for Impact) triage protocol: monitor simultaneous Shannon entropy spikes above 7.5 bits per byte combined with high I/O velocity and suspicious extension churn (.locked, .enc, .crypt, .wncry).
Immediate containment requires isolating the suspicious process and blocking egress connections before triggering clean snapshot verification.
"""
sec_playbook_2 = """
AutoVault reversible containment standard: in DEMO_MODE=True, incident response logs local SHA-256 snapshot receipts (QmDemo CID format) and simulates process isolation safely without touching unrelated host processes.
All path operations must validate targets through resolve_safe_path bounded to ALLOWED_BASE_DIR.
"""
retriever.index_chunks(
    chunk_text(sec_playbook_1, "doc_sec_1", secops_ws.id, "ransomware_ir_playbook.md")
    + chunk_text(sec_playbook_2, "doc_sec_2", secops_ws.id, "autovault_containment.md")
)


@app.get("/")
def root() -> Dict[str, str]:
    return {
        "service": "AutoVault / AI Search + Evaluation Platform API",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthCheckResponse)
def health_check() -> HealthCheckResponse:
    return HealthCheckResponse()


@app.post("/api/v1/workspaces", response_model=Workspace)
def create_workspace(ws: WorkspaceCreate) -> Workspace:
    workspace = Workspace(name=ws.name, description=ws.description)
    workspaces_db[workspace.id] = workspace
    return workspace


@app.get("/api/v1/workspaces", response_model=List[Workspace])
def list_workspaces() -> List[Workspace]:
    return list(workspaces_db.values())


@app.post("/api/v1/documents", response_model=Dict[str, Any])
def upload_document(doc: DocumentUpload) -> Dict[str, Any]:
    if doc.workspace_id not in workspaces_db:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc_id = f"doc_{uuid.uuid4().hex[:8]}"
    chunks = chunk_text(doc.content, doc_id, doc.workspace_id, doc.filename)
    if not chunks:
        raise HTTPException(status_code=400, detail="Document produced no indexable chunks")
    retriever.index_chunks(chunks)

    return {
        "doc_id": doc_id,
        "filename": doc.filename,
        "chunks_created": len(chunks),
        "workspace_id": doc.workspace_id,
    }


@app.post("/api/v1/search", response_model=List[SearchResultChunk])
def search_documents(query: SearchQuery) -> List[SearchResultChunk]:
    if query.workspace_id not in workspaces_db:
        raise HTTPException(status_code=404, detail="Workspace not found")

    if query.search_type == "bm25":
        results = retriever.bm25_search(query.query, query.workspace_id)
        res_chunks = []
        for chunk_id, score in results[: query.top_k]:
            c = retriever.chunks_db[chunk_id]
            res_chunks.append(
                SearchResultChunk(
                    chunk_id=c.id,
                    doc_id=c.doc_id,
                    content=c.content,
                    score=round(score, 4),
                    bm25_score=round(score, 4),
                    vector_score=0.0,
                    metadata=c.metadata,
                )
            )
        return res_chunks
    if query.search_type == "vector":
        results = retriever.vector_search(query.query, query.workspace_id)
        res_chunks = []
        for chunk_id, score in results[: query.top_k]:
            c = retriever.chunks_db[chunk_id]
            res_chunks.append(
                SearchResultChunk(
                    chunk_id=c.id,
                    doc_id=c.doc_id,
                    content=c.content,
                    score=round(score, 4),
                    bm25_score=0.0,
                    vector_score=round(score, 4),
                    metadata=c.metadata,
                )
            )
        return res_chunks
    return retriever.hybrid_search(query.query, query.workspace_id, top_k=query.top_k)


@app.post("/api/v1/ask", response_model=GroundedAnswerResponse)
def ask_question(req: GroundedAnswerRequest) -> GroundedAnswerResponse:
    if req.workspace_id not in workspaces_db:
        raise HTTPException(status_code=404, detail="Workspace not found")

    start_time = time.time()
    request_id = f"req_{uuid.uuid4().hex[:8]}"

    chunks = retriever.hybrid_search(req.query, req.workspace_id, top_k=req.top_k)
    answer, citations, citation_valid, confidence = generate_grounded_answer(req.query, chunks)

    latency_ms = (time.time() - start_time) * 1000.0
    tokens_used = len(req.query.split()) + sum(len(c.content.split()) for c in chunks) + len(answer.split())
    cost_usd = tokens_used * 0.000002

    logger_instance.log_request(
        request_id=request_id,
        query=req.query,
        retrieval_method=req.search_type,
        num_chunks_retrieved=len(chunks),
        num_chunks_used=min(len(chunks), 2),
        llm_provider="extractive_grounded",
        latency_ms=latency_ms,
        tokens_used=tokens_used,
        cost_usd=cost_usd,
        citation_valid=citation_valid,
    )

    return GroundedAnswerResponse(
        answer=answer,
        citations=citations,
        retrieved_chunks=chunks,
        citation_valid=citation_valid,
        confidence=confidence,
        request_id=request_id,
        latency_ms=round(latency_ms, 2),
        tokens_used=tokens_used,
        cost_usd=round(cost_usd, 6),
    )


@app.get("/api/v1/logs", response_model=List[SystemLogEntry])
def get_system_logs(limit: int = Query(50, ge=1, le=500)) -> List[SystemLogEntry]:
    return logger_instance.get_logs(limit=limit)


@app.get("/api/v1/security/metrics")
def get_security_metrics() -> Dict[str, Any]:
    """Return verified ML evaluation and latency benchmark reports generated by ml/train and scripts/benchmark."""
    root = Path(__file__).resolve().parent.parent
    metrics_path = root / "ml" / "metrics_report.json"
    bench_path = root / "ml" / "benchmark_report.json"
    if not metrics_path.is_file():
        raise HTTPException(status_code=404, detail="ML metrics report not found; run python -m ml.train")
    payload: Dict[str, Any] = {
        "ml_evaluation": json.loads(metrics_path.read_text(encoding="utf-8")),
        "benchmark": json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.is_file() else None,
    }
    return payload


@app.post("/api/v1/security/analyze", response_model=ThreatAnalyzeResponse)
def analyze_threat_telemetry(req: ThreatAnalyzeRequest) -> ThreatAnalyzeResponse:
    """Score behavioral file telemetry using the loaded XGBoost + IsolationForest ensemble."""
    t0 = time.perf_counter()
    res = threat_brain.analyze(req.entropy, req.io_velocity, req.extension_churn)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return ThreatAnalyzeResponse(**res, latency_ms=latency_ms)


@app.post("/api/v1/security/scan-folder", response_model=FolderScanResponse)
def scan_workspace_folder(req: FolderScanRequest) -> FolderScanResponse:
    """Safely scan up to 500 non-symlink files inside ALLOWED_BASE_DIR and evaluate ransomware risk."""
    base_dir = Path(os.environ.get("ALLOWED_BASE_DIR", str(_ROOT_DIR))).resolve()
    try:
        target_dir = resolve_safe_path(req.folder, allowed_base=base_dir)
    except ValueError as exc:
        msg = str(exc)
        status = 403 if "access denied" in msg.lower() or "escapes allowed base" in msg.lower() else 400
        raise HTTPException(status_code=status, detail=msg)

    if not target_dir.exists():
        raise HTTPException(status_code=404, detail="Target directory not found")
    if not target_dir.is_dir():
        raise HTTPException(status_code=400, detail="Target path must be a directory")

    entropies: List[float] = []
    suspicious_count = 0
    files_scanned = 0
    for entry in sorted(target_dir.rglob("*")):
        if files_scanned >= 500:
            break
        if entry.is_symlink() or not entry.is_file():
            continue
        files_scanned += 1
        ent = calculate_file_entropy_safe(entry)
        entropies.append(ent)
        if entry.suffix.lower() in SUSPICIOUS_EXTENSIONS:
            suspicious_count += 1

    mean_ent = round(sum(entropies) / len(entropies), 4) if entropies else 0.0
    max_ent = round(max(entropies), 4) if entropies else 0.0
    t0 = time.perf_counter()
    analysis_dict = threat_brain.analyze(max_ent, float(files_scanned), suspicious_count)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return FolderScanResponse(
        folder=os.path.relpath(str(target_dir), str(base_dir)),
        files_scanned=files_scanned,
        suspicious_files=suspicious_count,
        mean_entropy=mean_ent,
        max_entropy=max_ent,
        extension_churn=suspicious_count,
        analysis=ThreatAnalyzeResponse(**analysis_dict, latency_ms=latency_ms),
    )
