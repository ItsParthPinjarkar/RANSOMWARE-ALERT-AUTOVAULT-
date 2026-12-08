from fastapi.testclient import TestClient

from app.generation.citation_validator import validate_citations
from app.ingestion.chunker import chunk_text, clean_text
from app.main import app
from app.models.schemas import SearchResultChunk
from app.retrieval.hybrid_reranker import HybridRetriever

client = TestClient(app)


def test_root_and_health_endpoints():
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["status"] == "running"

    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_security_metrics_endpoint():
    resp = client.get("/api/v1/security/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert "ml_evaluation" in data
    assert "held_out_test_metrics" in data["ml_evaluation"]


def test_clean_and_chunk_text():
    raw_text = "  Hello   world! \r\n This is a test paragraph.  "
    cleaned = clean_text(raw_text)
    assert "Hello world!" in cleaned

    chunks = chunk_text(cleaned, "doc_test", "ws_test", "test.txt", chunk_size=10, overlap=2)
    assert len(chunks) >= 1
    assert chunks[0].doc_id == "doc_test"


def test_hybrid_retriever():
    retriever = HybridRetriever()
    chunks = chunk_text(
        "Python is a popular programming language for AI and machine learning.",
        "doc_py",
        "ws_1",
        "py.txt",
    )
    retriever.index_chunks(chunks)

    results = retriever.hybrid_search("programming language", "ws_1", top_k=5)
    assert len(results) >= 1
    assert results[0].doc_id == "doc_py"


def test_citation_validator():
    chunk = SearchResultChunk(
        chunk_id="chunk_doc1_0",
        doc_id="doc1",
        content="Remote work is allowed up to 3 days per week.",
        score=0.9,
    )
    answer = "Employees can work remotely up to 3 days [chunk_doc1_0]."
    citations, valid = validate_citations(answer, [chunk])
    assert valid is True
    assert len(citations) == 1
    assert citations[0].chunk_id == "chunk_doc1_0"


def test_ask_and_logs_endpoints():
    payload = {
        "workspace_id": "ws_default",
        "query": "What is the remote work policy?",
        "search_type": "hybrid",
        "top_k": 3,
    }
    response = client.post("/api/v1/ask", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "citations" in data
    assert data["citation_valid"] is True

    logs_resp = client.get("/api/v1/logs?limit=5")
    assert logs_resp.status_code == 200
    assert len(logs_resp.json()) >= 1


def test_workspace_crud_and_missing_workspace_404():
    ws_resp = client.post("/api/v1/workspaces", json={"name": "Test Sec", "description": "Testing"})
    assert ws_resp.status_code == 200
    ws_id = ws_resp.json()["id"]

    list_resp = client.get("/api/v1/workspaces")
    assert list_resp.status_code == 200
    assert any(w["id"] == ws_id for w in list_resp.json())

    for ep, body in [
        ("/api/v1/documents", {"workspace_id": "ws_missing", "filename": "a.txt", "content": "hello", "file_type": "txt"}),
        ("/api/v1/search", {"workspace_id": "ws_missing", "query": "hello", "top_k": 3, "search_type": "hybrid"}),
        ("/api/v1/ask", {"workspace_id": "ws_missing", "query": "hello", "top_k": 3, "search_type": "hybrid"}),
    ]:
        r = client.post(ep, json=body)
        assert r.status_code == 404
        assert r.json()["error"]["code"] == 404


def test_api_validation_and_malformed_uploads():
    # Path traversal in filename rejected
    r_trav = client.post(
        "/api/v1/documents",
        json={"workspace_id": "ws_default", "filename": "../../etc/passwd", "content": "abc", "file_type": "txt"},
    )
    assert r_trav.status_code == 422
    assert r_trav.json()["error"]["code"] == 422

    # Oversized document upload (>500,000 chars) rejected
    r_big = client.post(
        "/api/v1/documents",
        json={"workspace_id": "ws_default", "filename": "huge.txt", "content": "x" * 500_005, "file_type": "txt"},
    )
    assert r_big.status_code == 422

    # Empty content rejected
    r_empty = client.post(
        "/api/v1/documents",
        json={"workspace_id": "ws_default", "filename": "empty.txt", "content": "   ", "file_type": "txt"},
    )
    assert r_empty.status_code == 422

    # Invalid search_type and top_k bounds rejected
    r_bad_search = client.post(
        "/api/v1/search",
        json={"workspace_id": "ws_default", "query": "vpn", "top_k": 0, "search_type": "invalid_mode"},
    )
    assert r_bad_search.status_code == 422

    # Invalid logs limit rejected
    r_bad_logs = client.get("/api/v1/logs?limit=99999")
    assert r_bad_logs.status_code == 422


def test_document_upload_and_search_modes():
    ws_resp = client.post("/api/v1/workspaces", json={"name": "SecOps", "description": "Ransomware playbook"})
    assert ws_resp.status_code == 200
    ws_id = ws_resp.json()["id"]

    up_resp = client.post(
        "/api/v1/documents",
        json={
            "workspace_id": ws_id,
            "filename": "playbook.md",
            "content": "Emergency lockdown isolates endpoints and preserves IPFS clean snapshots.",
            "file_type": "md",
        },
    )
    assert up_resp.status_code == 200
    assert up_resp.json()["chunks_created"] >= 1

    for mode in ("bm25", "vector", "hybrid"):
        s_resp = client.post(
            "/api/v1/search",
            json={"workspace_id": ws_id, "query": "lockdown IPFS", "top_k": 3, "search_type": mode},
        )
        assert s_resp.status_code == 200
        results = s_resp.json()
        assert len(results) >= 1
        assert "IPFS" in results[0]["content"]


def test_eval_metrics_and_suite():
    from eval.metrics import (
        calculate_faithfulness,
        calculate_mrr,
        calculate_ndcg_at_k,
        calculate_precision_at_k,
        calculate_recall_at_k,
    )
    from eval.run_eval import run_evaluation_suite

    assert calculate_recall_at_k(["d1", "d2"], {"d1"}, k=2) == 1.0
    assert calculate_precision_at_k(["d1", "d2"], {"d1"}, k=2) == 0.5
    assert calculate_mrr(["d2", "d1"], {"d1"}) == 0.5
    assert calculate_ndcg_at_k(["d1"], {"d1"}, k=1) == 1.0
    assert calculate_faithfulness("Remote VPN access required.", ["Company policy requires remote VPN."]) > 0.0
    assert run_evaluation_suite() is True


def test_secops_playbook_and_security_analyze():
    ask_resp = client.post(
        "/api/v1/ask",
        json={
            "workspace_id": "ws_secops",
            "query": "MITRE T1486 ransomware containment",
            "search_type": "hybrid",
            "top_k": 3,
        },
    )
    assert ask_resp.status_code == 200
    assert "T1486" in ask_resp.json()["answer"]

    benign_resp = client.post(
        "/api/v1/security/analyze",
        json={"entropy": 3.5, "io_velocity": 4.0, "extension_churn": 0},
    )
    assert benign_resp.status_code == 200
    assert benign_resp.json()["is_threat"] is False
    assert benign_resp.json()["threat_level"] == "NORMAL"

    attack_resp = client.post(
        "/api/v1/security/analyze",
        json={"entropy": 7.91, "io_velocity": 82.0, "extension_churn": 6},
    )
    assert attack_resp.status_code == 200
    assert attack_resp.json()["is_threat"] is True
    assert attack_resp.json()["threat_level"] == "CRITICAL"

    bad_resp = client.post(
        "/api/v1/security/analyze",
        json={"entropy": 12.5, "io_velocity": -5.0, "extension_churn": 0},
    )
    assert bad_resp.status_code == 422


def test_security_scan_folder_and_traversal_guard(tmp_path, monkeypatch):
    from scripts.simulate_activity import run_activity_scenario

    monkeypatch.setenv("ALLOWED_BASE_DIR", str(tmp_path))
    sub = tmp_path / "vault_sample"
    run_activity_scenario(sub, mode="mixed", seed=42)

    scan_ok = client.post("/api/v1/security/scan-folder", json={"folder": "vault_sample"})
    assert scan_ok.status_code == 200
    body = scan_ok.json()
    assert body["files_scanned"] == 14
    assert body["suspicious_files"] == 6
    assert body["max_entropy"] > 7.4
    assert body["analysis"]["is_threat"] is True

    # Traversal outside ALLOWED_BASE_DIR rejected cleanly
    scan_trav = client.post("/api/v1/security/scan-folder", json={"folder": "../../"})
    assert scan_trav.status_code == 403
    assert scan_trav.json()["error"]["code"] == 403

    # Missing directory rejected with 404
    scan_missing = client.post("/api/v1/security/scan-folder", json={"folder": "does_not_exist"})
    assert scan_missing.status_code == 404
