import React, { useState, useEffect, useRef } from 'react';

const API_BASE = "http://localhost:8000";

export default function App() {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isStudioOpen, setIsStudioOpen] = useState(false);
  const [studioTab, setStudioTab] = useState("search");

  const toggleBtnRef = useRef(null);

  // Search & QA State
  const [workspaceId, setWorkspaceId] = useState("ws_secops");
  const [query, setQuery] = useState("What is the MITRE T1486 containment protocol?");
  const [searchType, setSearchType] = useState("hybrid");
  const [topK, setTopK] = useState(5);
  const [answerData, setAnswerData] = useState(null);
  const [isSearching, setIsSearching] = useState(false);

  // Live Threat Analyzer State (POST /api/v1/security/analyze)
  const [analyzeResult, setAnalyzeResult] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  // Document Ingestion & File Upload State
  const [selectedFile, setSelectedFile] = useState(null);
  const [filename, setFilename] = useState("security_policy.md");
  const [fileType, setFileType] = useState("md");
  const [docContent, setDocContent] = useState(
    "Security Policy: All remote connections must use corporate VPN with multi-factor authentication (MFA). Access reviews occur quarterly."
  );
  const [ingestStatus, setIngestStatus] = useState(null);
  const [isIngesting, setIsIngesting] = useState(false);

  // Observability & Logs State
  const [logs, setLogs] = useState([]);
  const [isLogsLoading, setIsLogsLoading] = useState(false);
  const [apiError, setApiError] = useState(null);

  // Evaluation Metrics State (populated live from /api/v1/security/metrics)
  const [evalMetrics, setEvalMetrics] = useState(null);
  const [isEvalRunning, setIsEvalRunning] = useState(false);

  // Manage body scroll and keys
  useEffect(() => {
    if (isMenuOpen) {
      document.body.classList.add('menu-open');
    } else {
      document.body.classList.remove('menu-open');
    }

    if (isStudioOpen) {
      document.body.classList.add('studio-open');
    } else {
      document.body.classList.remove('studio-open');
    }

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        if (isStudioOpen) {
          setIsStudioOpen(false);
        } else if (isMenuOpen) {
          setIsMenuOpen(false);
          if (toggleBtnRef.current) toggleBtnRef.current.focus();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      document.body.classList.remove('menu-open');
      document.body.classList.remove('studio-open');
    };
  }, [isMenuOpen, isStudioOpen]);

  // Auto close mobile menu on desktop resize
  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 901 && isMenuOpen) {
        setIsMenuOpen(false);
      }
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, [isMenuOpen]);

  const closeMenu = () => {
    setIsMenuOpen(false);
    if (toggleBtnRef.current) toggleBtnRef.current.focus();
  };

  const fetchLogs = async () => {
    setIsLogsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/logs`);
      if (res.ok) {
        const data = await res.json();
        setLogs(data);
        setApiError(null);
      } else {
        setApiError(`Failed to load logs (HTTP ${res.status})`);
      }
    } catch (err) {
      setLogs([]);
      setApiError(`Backend API offline at ${API_BASE} (${err?.message || "connection refused"}).`);
    } finally {
      setIsLogsLoading(false);
    }
  };

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    setIsSearching(true);
    setApiError(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: workspaceId,
          query: query,
          search_type: searchType,
          top_k: topK
        })
      });
      const data = await res.json();
      if (res.ok) {
        setAnswerData(data);
        fetchLogs();
      } else {
        setAnswerData(null);
        setApiError(data?.error?.message || `Search error (HTTP ${res.status})`);
      }
    } catch (err) {
      setAnswerData(null);
      setApiError(`Backend API unreachable (${err?.message || "connection refused"}). Start with: python run.py`);
    } finally {
      setIsSearching(false);
    }
  };

  // Handle local file selection (PDF, TXT, MD, CSV, JSON)
  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setSelectedFile(file);
    setFilename(file.name);
    const ext = file.name.split('.').pop().toLowerCase();
    setFileType(ext);

    const reader = new FileReader();
    reader.onload = (event) => {
      const text = event.target.result;
      setDocContent(text);
      setIngestStatus(`File loaded: ${file.name} (${(file.size / 1024).toFixed(1)} KB). Ready to index.`);
    };

    if (ext === 'pdf') {
      // Basic text extraction for PDF / binary preview
      reader.readAsText(file);
    } else {
      reader.readAsText(file);
    }
  };

  const handleIngest = async (e) => {
    e.preventDefault();
    setIsIngesting(true);
    setIngestStatus("Parsing document, chunking text, and building hybrid search index...");
    try {
      const res = await fetch(`${API_BASE}/api/v1/documents`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: workspaceId,
          filename: filename,
          content: docContent,
          file_type: fileType
        })
      });
      const data = await res.json();
      if (res.ok) {
        setIngestStatus(`SUCCESS: Successfully ingested "${data.filename}" into ${data.chunks_created} indexed chunks!`);
      } else {
        setIngestStatus(`ERROR: ${data?.error?.message || `HTTP ${res.status}`}`);
      }
    } catch (err) {
      setIngestStatus(`ERROR: Backend API unreachable at ${API_BASE} (${err?.message || "offline"}).`);
    } finally {
      setIsIngesting(false);
    }
  };

  const runEvaluationBenchmark = async () => {
    setIsEvalRunning(true);
    setApiError(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/security/metrics`);
      const data = await res.json();
      if (!res.ok) {
        setEvalMetrics(null);
        setApiError(data?.error?.message || `Failed to fetch security metrics (HTTP ${res.status})`);
      } else {
        const xgb = data?.ml_evaluation?.models?.xgboost?.metrics || {};
        const p95 = data?.benchmark?.inference_latency_ms?.p95;
        setEvalMetrics({
          rocAuc: xgb.roc_auc != null ? xgb.roc_auc.toFixed(4) : "—",
          f1Score: xgb.f1 != null ? xgb.f1.toFixed(4) : "—",
          recall: xgb.recall != null ? xgb.recall.toFixed(4) : "—",
          p95Latency: p95 != null ? p95.toFixed(2) : "—",
        });
      }
    } catch (err) {
      setEvalMetrics(null);
      setApiError(`Backend API offline (${err?.message || "connection refused"}). Start with \`python run.py\`.`);
    } finally {
      setIsEvalRunning(false);
    }
  };

  const runLiveThreatCheck = async (entropy, ioVelocity, extensionChurn) => {
    setIsAnalyzing(true);
    setApiError(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/security/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          entropy,
          io_velocity: ioVelocity,
          extension_churn: extensionChurn,
        }),
      });
      const data = await res.json();
      if (res.ok) {
        setAnalyzeResult(data);
      } else {
        setApiError(data?.error?.message || `Threat analyze failed (HTTP ${res.status})`);
      }
    } catch (err) {
      setApiError(`Backend API unreachable (${err?.message || "offline"}). Start with: python run.py`);
    } finally {
      setIsAnalyzing(false);
    }
  };

  const openStudioWithTab = (tab) => {
    setStudioTab(tab);
    setIsStudioOpen(true);
    closeMenu();
    if (tab === 'search' && !answerData) {
      handleSearch();
    } else if (tab === 'evaluation' && !evalMetrics) {
      runEvaluationBenchmark();
    } else if (tab === 'observability') {
      fetchLogs();
    }
  };

  return (
    <div className="hero">
      {/* Background Media & Scrim */}
      <div className="hero__media">
        <video
          className="hero__video"
          autoPlay
          muted
          loop
          playsInline
          preload="auto"
          poster="https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260806_132328_5f9029c8-218f-4489-82b6-29ff2849920e.png"
        >
          <source
            src="https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260806_133255_956f653f-5d80-4b06-abd5-0f46c98b60fa.mp4"
            type="video/mp4"
          />
        </video>
        <div className="hero__scrim" aria-hidden="true" />
      </div>

      {/* Row 1: Top Navbar */}
      <header className="nav">
        <a href="#" className="nav__logo">
          ECHOID
        </a>

        <div className="nav__cluster">
          <nav className="nav__links" aria-label="Main Navigation">
            <button className="nav__link" onClick={() => openStudioWithTab('search')}>
              SEARCH
            </button>
            <button className="nav__link" onClick={() => openStudioWithTab('ingestion')}>
              UPLOAD FILE
            </button>
            <button className="nav__link" onClick={() => openStudioWithTab('evaluation')}>
              EVALUATION
            </button>
            <button className="nav__link" onClick={() => openStudioWithTab('observability')}>
              LOGS
            </button>
          </nav>

          <button className="nav__cta" onClick={() => openStudioWithTab('search')}>
            PROCEED TO EVAL STUDIO
          </button>

          <button
            ref={toggleBtnRef}
            type="button"
            className={`nav__toggle ${isMenuOpen ? 'is-active' : ''}`}
            onClick={() => setIsMenuOpen(!isMenuOpen)}
            aria-expanded={isMenuOpen}
            aria-controls="mobileMenu"
            aria-label={isMenuOpen ? 'Close menu' : 'Open menu'}
          >
            <span className="nav__toggle-bar nav__toggle-bar--1" />
            <span className="nav__toggle-bar nav__toggle-bar--2" />
            <span className="nav__toggle-bar nav__toggle-bar--3" />
          </button>
        </div>
      </header>

      {/* Mobile Menu Overlay */}
      <div
        id="mobileMenu"
        className={`mobile-menu ${isMenuOpen ? 'is-open' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-label="Site menu"
        aria-hidden={!isMenuOpen}
        inert={!isMenuOpen ? '' : undefined}
        onClick={(e) => e.target === e.currentTarget && closeMenu()}
      >
        <button
          className="mobile-menu__link mobile-menu__item"
          style={{ '--i': 0 }}
          onClick={() => openStudioWithTab('search')}
        >
          SEARCH
        </button>
        <button
          className="mobile-menu__link mobile-menu__item"
          style={{ '--i': 1 }}
          onClick={() => openStudioWithTab('ingestion')}
        >
          UPLOAD FILE
        </button>
        <button
          className="mobile-menu__link mobile-menu__item"
          style={{ '--i': 2 }}
          onClick={() => openStudioWithTab('evaluation')}
        >
          EVALUATION
        </button>
        <button
          className="mobile-menu__link mobile-menu__item"
          style={{ '--i': 3 }}
          onClick={() => openStudioWithTab('observability')}
        >
          LOGS
        </button>
        <button
          className="mobile-menu__cta mobile-menu__item"
          style={{ '--i': 4 }}
          onClick={() => openStudioWithTab('search')}
        >
          PROCEED TO EVAL STUDIO
        </button>
      </div>

      {/* Row 2: Right Panel */}
      <main className="hero__body">
        <div className="panel">
          <div className="panel__chip">[ VOICE ENTRY ]</div>

          <h1 className="panel__title">ECHOID</h1>

          <p className="panel__tagline">Production AI Search, Citation Validation & Quality Evaluation Platform.</p>

          <div style={{ marginTop: 'clamp(32px, 4vw, 64px)', width: '100%' }}>
            <button
              type="button"
              className="btn btn--solid"
              style={{
                padding: '22px 32px',
                fontSize: '15px',
                letterSpacing: '0.22em',
                background: '#ffffff',
                color: '#000000',
                fontWeight: '600'
              }}
              onClick={() => openStudioWithTab('search')}
            >
              PROCEED TO EVAL STUDIO
            </button>
          </div>
        </div>
      </main>

      {/* Row 3: Legal Footer */}
      <footer className="hero__footer">
        Opening an e.xyz account signals that you accept our Privacy Notice and Service Contract.
      </footer>

      {/* AI SEARCH & EVALUATION STUDIO MODAL */}
      <div
        className={`studio-modal ${isStudioOpen ? 'is-open' : ''}`}
        role="dialog"
        aria-modal="true"
        aria-label="AI Search and Evaluation Studio"
        aria-hidden={!isStudioOpen}
        inert={!isStudioOpen ? '' : undefined}
      >
        <div className="studio-header">
          <div className="studio-title">
            <span>AutoVault SecOps &amp; Evaluation Studio</span>
            <span className="studio-badge">HYBRID SECOPS v0.2</span>
          </div>
          <button className="studio-close-btn" onClick={() => setIsStudioOpen(false)}>
            [ EXIT STUDIO ESC ]
          </button>
        </div>

        <div className="studio-body">
          {/* Studio Navigation Tabs */}
          <div className="studio-tabs">
            <button
              className={`studio-tab-btn ${studioTab === 'search' ? 'active' : ''}`}
              onClick={() => setStudioTab('search')}
            >
              Hybrid Search & Grounded QA
            </button>
            <button
              className={`studio-tab-btn ${studioTab === 'ingestion' ? 'active' : ''}`}
              onClick={() => setStudioTab('ingestion')}
            >
              Upload & Ingest Document File
            </button>
            <button
              className={`studio-tab-btn ${studioTab === 'evaluation' ? 'active' : ''}`}
              onClick={() => setStudioTab('evaluation')}
            >
              Evaluation Thresholds
            </button>
            <button
              className={`studio-tab-btn ${studioTab === 'observability' ? 'active' : ''}`}
              onClick={() => setStudioTab('observability')}
            >
              Request Traces & Observability
            </button>
          </div>

          {/* STUDIO TAB 1: HYBRID SEARCH & QA */}
          {studioTab === 'search' && (
            <div>
              <div className="studio-card">
                <div className="studio-card-title">Execute Grounded Query</div>
                <form onSubmit={handleSearch}>
                  <input
                    type="text"
                    className="studio-input"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Enter query string..."
                  />

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 140px', gap: '16px', marginTop: '20px' }}>
                    <div>
                      <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>WORKSPACE</label>
                      <select
                        className="studio-input"
                        style={{ fontSize: '13px', paddingTop: '6px' }}
                        value={workspaceId}
                        onChange={(e) => setWorkspaceId(e.target.value)}
                      >
                        <option value="ws_secops">SECOPS PLAYBOOKS (MITRE T1486)</option>
                        <option value="ws_default">COMPANY POLICY BASELINE</option>
                      </select>
                    </div>

                    <div>
                      <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>SEARCH MODE</label>
                      <select
                        className="studio-input"
                        style={{ fontSize: '13px', paddingTop: '6px' }}
                        value={searchType}
                        onChange={(e) => setSearchType(e.target.value)}
                      >
                        <option value="hybrid">HYBRID (BM25 + DENSE VECTOR RRF)</option>
                        <option value="vector">DENSE VECTOR COSINE SIMILARITY</option>
                        <option value="bm25">BM25 KEYWORD MATCHING</option>
                      </select>
                    </div>

                    <div>
                      <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>TOP-K CHUNKS: {topK}</label>
                      <input
                        type="range"
                        min="1"
                        max="10"
                        value={topK}
                        onChange={(e) => setTopK(parseInt(e.target.value))}
                        style={{ width: '100%', marginTop: '12px' }}
                      />
                    </div>

                    <div style={{ display: 'flex', alignItems: 'flex-end' }}>
                      <button type="submit" className="btn btn--solid" disabled={isSearching}>
                        {isSearching ? 'RUNNING...' : 'SUBMIT'}
                      </button>
                    </div>
                  </div>
                </form>
              </div>

              {isSearching && (
                <div className="studio-card" style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--accent)' }}>
                  Querying FastAPI hybrid retrieval endpoint...
                </div>
              )}

              {!isSearching && !answerData && (
                <div className="studio-card" style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--text-dim)' }}>
                  No query executed yet. Enter a query above and click SUBMIT while the backend is running (`python run.py`).
                </div>
              )}

              {answerData && (
                <div>
                  <div className="studio-card">
                    <div className="studio-card-title">
                      <span>Grounded LLM Answer</span>
                      <span style={{ color: answerData.citation_valid ? 'var(--success)' : 'var(--danger)' }}>
                        {answerData.citation_valid ? '[CITATIONS VALIDATED]' : '[UNVALIDATED CITATIONS]'}
                      </span>
                    </div>

                    <p style={{ fontSize: '15px', lineHeight: '1.6', color: '#ffffff', marginBottom: '16px' }}>
                      {answerData.answer}
                    </p>

                    <div style={{ display: 'flex', gap: '24px', fontFamily: 'var(--font-mono)', fontSize: '11px', color: 'var(--text-dim)', paddingTop: '12px', borderTop: '1px solid var(--line-strong)' }}>
                      <span>REQUEST ID: <code style={{ color: 'var(--accent)' }}>{answerData.request_id}</code></span>
                      <span>LATENCY: <strong style={{ color: '#fff' }}>{answerData.latency_ms}ms</strong></span>
                      <span>TOKENS: <strong style={{ color: '#fff' }}>{answerData.tokens_used}</strong></span>
                      <span>EST. COST: <strong style={{ color: '#fff' }}>${answerData.cost_usd}</strong></span>
                    </div>
                  </div>

                  <div className="studio-card">
                    <div className="studio-card-title">Verified Citations ({answerData.citations.length})</div>
                    {answerData.citations.map((c) => (
                      <div key={c.id} style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid var(--line-strong)', padding: '12px 16px', marginBottom: '10px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontFamily: 'var(--font-mono)', fontSize: '11px', marginBottom: '6px' }}>
                          <span style={{ color: 'var(--accent)' }}>[{c.id}] {c.source_filename}</span>
                          <span style={{ color: 'var(--text-dimmer)' }}>{c.chunk_id}</span>
                        </div>
                        <p style={{ fontSize: '13px', color: 'var(--text-dim)', fontStyle: 'italic' }}>
                          "{c.excerpt}"
                        </p>
                      </div>
                    ))}
                  </div>

                  <div className="studio-card">
                    <div className="studio-card-title">Retrieved Chunks & Score Breakdown</div>
                    <table className="studio-table">
                      <thead>
                        <tr>
                          <th>CHUNK ID</th>
                          <th>FILENAME</th>
                          <th>RRF SCORE</th>
                          <th>BM25 SCORE</th>
                          <th>VECTOR SCORE</th>
                          <th>CONTENT EXCERPT</th>
                        </tr>
                      </thead>
                      <tbody>
                        {answerData.retrieved_chunks.map((chunk) => (
                          <tr key={chunk.chunk_id}>
                            <td>{chunk.chunk_id}</td>
                            <td>{chunk.metadata.filename || 'doc'}</td>
                            <td style={{ color: 'var(--accent)', fontWeight: '600' }}>{chunk.score}</td>
                            <td>{chunk.bm25_score}</td>
                            <td>{chunk.vector_score}</td>
                            <td style={{ maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {chunk.content}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* STUDIO TAB 2: INGESTION PIPELINE & FILE UPLOAD */}
          {studioTab === 'ingestion' && (
            <div className="studio-card">
              <div className="studio-card-title">Upload & Ingest Document File (PDF, TXT, MD, CSV, JSON)</div>
              <form onSubmit={handleIngest}>
                {/* File Upload Box */}
                <div style={{ border: '2px dashed var(--line-strong)', padding: '24px', textAlign: 'center', marginBottom: '20px', background: 'rgba(255,255,255,0.02)' }}>
                  <label style={{ cursor: 'pointer', display: 'block' }}>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '13px', color: 'var(--accent)', marginBottom: '8px' }}>
                      [ CLICK HERE TO CHOOSE FILE FROM YOUR COMPUTER ]
                    </div>
                    <div style={{ fontSize: '12px', color: 'var(--text-dim)' }}>
                      Supported file formats: PDF, Markdown (.md), Plain Text (.txt), CSV, JSON
                    </div>
                    <input
                      type="file"
                      accept=".pdf,.md,.txt,.csv,.json"
                      onChange={handleFileChange}
                      style={{ display: 'none' }}
                    />
                  </label>
                  {selectedFile && (
                    <div style={{ marginTop: '12px', fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--success)' }}>
                      Selected File: {selectedFile.name} ({(selectedFile.size / 1024).toFixed(1)} KB)
                    </div>
                  )}
                </div>

                <div style={{ marginBottom: '16px' }}>
                  <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>INDEX FILENAME</label>
                  <input
                    type="text"
                    className="studio-input"
                    value={filename}
                    onChange={(e) => setFilename(e.target.value)}
                    required
                  />
                </div>

                <div style={{ marginBottom: '16px' }}>
                  <label style={{ fontSize: '11px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)' }}>DOCUMENT EXTRACTED TEXT CONTENT</label>
                  <textarea
                    className="studio-input"
                    rows="6"
                    style={{ fontSize: '14px', border: '1px solid var(--line-strong)', padding: '12px', marginTop: '6px' }}
                    value={docContent}
                    onChange={(e) => setDocContent(e.target.value)}
                    required
                  />
                </div>

                <button type="submit" className="btn btn--solid" disabled={isIngesting}>
                  {isIngesting ? 'INDEXING DOCUMENT...' : 'PARSE, CHUNK & BUILD VECTORS'}
                </button>
              </form>

              {ingestStatus && (
                <div style={{ marginTop: '16px', padding: '12px', background: 'rgba(34, 197, 94, 0.1)', border: '1px solid rgba(34, 197, 94, 0.3)', color: 'var(--success)', fontFamily: 'var(--font-mono)', fontSize: '12px' }}>
                  {ingestStatus}
                </div>
              )}
            </div>
          )}

          {apiError && (
            <div style={{ marginBottom: '16px', padding: '12px', background: 'rgba(239, 68, 68, 0.12)', border: '1px solid rgba(239, 68, 68, 0.4)', color: '#fca5a5', fontFamily: 'var(--font-mono)', fontSize: '12px' }}>
              {apiError}
            </div>
          )}

          {/* STUDIO TAB 3: EVALUATION THRESHOLDS */}
          {studioTab === 'evaluation' && (
            <div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
                <span className="studio-card-title" style={{ margin: 0 }}>Live ML Detection &amp; Latency Metrics (Held-Out Simulated Test Split)</span>
                <button className="btn btn--solid" style={{ width: 'auto', padding: '10px 20px' }} onClick={runEvaluationBenchmark} disabled={isEvalRunning}>
                  {isEvalRunning ? 'FETCHING METRICS...' : 'REFRESH LIVE METRICS'}
                </button>
              </div>

              <div className="studio-metrics-grid">
                <div className="studio-metric-card">
                  <div className="studio-metric-label">XGBoost ROC-AUC</div>
                  <div className="studio-metric-val">{evalMetrics ? evalMetrics.rocAuc : '—'}</div>
                  <div style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', marginTop: '6px' }}>24 held-out simulated sessions | python -m ml.evaluate</div>
                </div>

                <div className="studio-metric-card">
                  <div className="studio-metric-label">XGBoost F1 Score</div>
                  <div className="studio-metric-val">{evalMetrics ? evalMetrics.f1Score : '—'}</div>
                  <div style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', marginTop: '6px' }}>n_jobs=1 | Val-tuned threshold</div>
                </div>

                <div className="studio-metric-card">
                  <div className="studio-metric-label">XGBoost Recall (TPR)</div>
                  <div className="studio-metric-val">{evalMetrics ? evalMetrics.recall : '—'}</div>
                  <div style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', marginTop: '6px' }}>Held-out attack windows</div>
                </div>

                <div className="studio-metric-card">
                  <div className="studio-metric-label">Inference p95 Latency</div>
                  <div className="studio-metric-val">{evalMetrics && evalMetrics.p95Latency !== '—' ? `${evalMetrics.p95Latency}ms` : '—'}</div>
                  <div style={{ fontSize: '10px', fontFamily: 'var(--font-mono)', color: 'var(--text-dim)', marginTop: '6px' }}>python -m scripts.benchmark</div>
                </div>
              </div>

              <div className="studio-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                  <div className="studio-card-title" style={{ margin: 0 }}>Live ML Threat Analyzer (`POST /api/v1/security/analyze`)</div>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    <button
                      type="button"
                      className="btn btn--outline"
                      style={{ padding: '6px 12px', fontSize: '11px' }}
                      onClick={() => runLiveThreatCheck(3.6, 5.0, 0)}
                      disabled={isAnalyzing}
                    >
                      TEST BENIGN (3.6b)
                    </button>
                    <button
                      type="button"
                      className="btn btn--solid"
                      style={{ padding: '6px 12px', fontSize: '11px' }}
                      onClick={() => runLiveThreatCheck(7.91, 80.0, 6)}
                      disabled={isAnalyzing}
                    >
                      TEST ATTACK BURST (7.91b)
                    </button>
                  </div>
                </div>
                {analyzeResult ? (
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: analyzeResult.is_threat ? 'var(--danger)' : 'var(--success)' }}>
                    VERDICT: {analyzeResult.threat_level} | Action: {analyzeResult.recommendation} | XGB Prob: {analyzeResult.xgb_probability} | IsoForest: {analyzeResult.iso_anomaly_score} | Latency: {analyzeResult.latency_ms}ms
                  </div>
                ) : (
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '12px', color: 'var(--text-dim)' }}>
                    Click a preset above to run live ThreatBrain inference through FastAPI.
                  </div>
                )}
              </div>

              <div className="studio-card">
                <div className="studio-card-title">Golden Dataset Queries (eval/golden_dataset.json)</div>
                <table className="studio-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>QUESTION</th>
                      <th>GROUND TRUTH EXPECTED ANSWER</th>
                      <th>EXPECTED DOC</th>
                      <th>EVALUATION</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>q1</td>
                      <td>What is the remote work policy?</td>
                      <td>Employees can work remotely up to 3 days per week...</td>
                      <td>doc_hr_1</td>
                      <td style={{ color: 'var(--text-dim)' }}>Run eval CLI</td>
                    </tr>
                    <tr>
                      <td>q2</td>
                      <td>How many days of PTO do employees receive?</td>
                      <td>Annual paid time off accrual rate is 20 days per year...</td>
                      <td>doc_hr_2</td>
                      <td style={{ color: 'var(--text-dim)' }}>Run eval CLI</td>
                    </tr>
                    <tr>
                      <td>q3</td>
                      <td>What are security requirements for remote connections?</td>
                      <td>Must use company corporate VPN with MFA...</td>
                      <td>doc_hr_1</td>
                      <td style={{ color: 'var(--text-dim)' }}>Run eval CLI</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* STUDIO TAB 4: OBSERVABILITY & TRACE LOGS */}
          {studioTab === 'observability' && (
            <div className="studio-card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <div className="studio-card-title" style={{ margin: 0 }}>Observability Request Traces &amp; Cost Logs</div>
                <button className="btn btn--outline" style={{ padding: '6px 12px', fontSize: '11px' }} onClick={fetchLogs} disabled={isLogsLoading}>
                  {isLogsLoading ? 'LOADING...' : 'REFRESH LOGS'}
                </button>
              </div>
              {isLogsLoading ? (
                <div style={{ padding: '16px', color: 'var(--accent)', fontFamily: 'var(--font-mono)', fontSize: '12px' }}>
                  Fetching request logs from FastAPI backend...
                </div>
              ) : logs.length === 0 ? (
                <div style={{ padding: '16px', color: 'var(--text-dim)', fontFamily: 'var(--font-mono)', fontSize: '12px' }}>
                  No request logs recorded yet. Run a search query while the FastAPI backend is online.
                </div>
              ) : (
              <table className="studio-table">
                <thead>
                  <tr>
                    <th>REQUEST ID</th>
                    <th>QUERY</th>
                    <th>METHOD</th>
                    <th>RETRIEVED</th>
                    <th>LATENCY</th>
                    <th>TOKENS</th>
                    <th>COST (USD)</th>
                    <th>CITATIONS</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((log, idx) => (
                    <tr key={idx}>
                      <td style={{ color: 'var(--accent)' }}>{log.request_id}</td>
                      <td>{log.query}</td>
                      <td>{log.retrieval_method}</td>
                      <td>{log.num_chunks_retrieved} chunks</td>
                      <td>{log.latency_ms}ms</td>
                      <td>{log.tokens_used}</td>
                      <td>${log.cost_usd}</td>
                      <td style={{ color: log.citation_valid ? 'var(--success)' : 'var(--danger)' }}>
                        {log.citation_valid ? 'VALID' : 'INVALID'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
