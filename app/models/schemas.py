import os
import time
import uuid
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, json_schema_extra={"example": "Company Policies"})
    description: Optional[str] = Field(
        None,
        max_length=500,
        json_schema_extra={"example": "HR, IT, and Security policies documentation"},
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Workspace name cannot be blank")
        return cleaned


class Workspace(BaseModel):
    id: str = Field(default_factory=lambda: f"ws_{uuid.uuid4().hex[:8]}")
    name: str
    description: Optional[str] = None
    created_at: float = Field(default_factory=time.time)


class DocumentUpload(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=64)
    filename: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1, max_length=500_000)
    file_type: Literal["txt", "md", "pdf", "json", "csv", "log"] = Field(
        "txt", json_schema_extra={"example": "pdf, md, txt"}
    )

    @field_validator("filename")
    @classmethod
    def sanitize_filename(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or ".." in cleaned or "/" in cleaned or "\\" in cleaned:
            raise ValueError("Invalid filename: path traversal characters are not allowed")
        return os.path.basename(cleaned)

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Document content cannot be empty")
        return v


class DocumentChunk(BaseModel):
    id: str
    doc_id: str
    workspace_id: str
    content: str
    chunk_index: int
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SearchQuery(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=64)
    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(5, ge=1, le=50)
    search_type: Literal["hybrid", "vector", "bm25"] = Field(
        "hybrid", json_schema_extra={"example": "hybrid, vector, bm25"}
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Search query cannot be blank")
        return cleaned


class SearchResultChunk(BaseModel):
    chunk_id: str
    doc_id: str
    content: str
    score: float
    bm25_score: float = 0.0
    vector_score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    id: int
    chunk_id: str
    doc_id: str
    source_filename: str
    excerpt: str
    valid: bool = True


class GroundedAnswerRequest(BaseModel):
    workspace_id: str = Field(..., min_length=1, max_length=64)
    query: str = Field(..., min_length=1, max_length=1000)
    search_type: Literal["hybrid", "vector", "bm25"] = "hybrid"
    top_k: int = Field(5, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Query cannot be blank")
        return cleaned


class GroundedAnswerResponse(BaseModel):
    answer: str
    citations: List[Citation]
    retrieved_chunks: List[SearchResultChunk]
    citation_valid: bool
    confidence: str = Field("high", json_schema_extra={"example": "high, low"})
    request_id: str
    latency_ms: float
    tokens_used: int
    cost_usd: float


class HealthCheckResponse(BaseModel):
    status: str = "ok"
    database: str = "connected"
    vector_store: str = "connected"
    llm_provider: str = "available"


class SystemLogEntry(BaseModel):
    request_id: str
    query: str
    retrieval_method: str
    num_chunks_retrieved: int
    num_chunks_used: int
    llm_provider: str
    latency_ms: float
    tokens_used: int
    cost_usd: float
    citation_valid: bool
    error: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)


class ThreatAnalyzeRequest(BaseModel):
    entropy: float = Field(..., ge=0.0, le=8.0, json_schema_extra={"example": 7.85})
    io_velocity: float = Field(..., ge=0.0, le=100_000.0, json_schema_extra={"example": 65.0})
    extension_churn: int = Field(..., ge=0, le=10_000, json_schema_extra={"example": 6})


class ThreatAnalyzeResponse(BaseModel):
    is_threat: bool
    anomaly_score: float
    confidence: float
    threat_level: Literal["NORMAL", "ELEVATED", "HIGH", "CRITICAL"]
    recommendation: str
    xgb_probability: Optional[float] = None
    iso_anomaly_score: Optional[float] = None
    input_sanitized: bool
    model_version: str
    latency_ms: float


class FolderScanRequest(BaseModel):
    folder: str = Field(..., min_length=1, max_length=255, json_schema_extra={"example": "./agent/test_vault"})

    @field_validator("folder")
    @classmethod
    def validate_folder(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or "\x00" in cleaned:
            raise ValueError("Folder path cannot be empty or contain null bytes")
        return cleaned


class FolderScanResponse(BaseModel):
    folder: str
    files_scanned: int
    suspicious_files: int
    mean_entropy: float
    max_entropy: float
    extension_churn: int
    analysis: ThreatAnalyzeResponse
