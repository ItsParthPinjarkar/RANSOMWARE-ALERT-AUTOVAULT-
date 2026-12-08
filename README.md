<p align="center">
  <img src="assets/autovault-architecture.svg" alt="AutoVault Behavioral Ransomware Defense Architecture" width="100%" />
</p>

# AutoVault — AI-Powered Ransomware Detection & Reversible Containment

[![Branch](https://img.shields.io/badge/Branch-main%20(single)-00ffaa?style=for-the-badge)](https://github.com/ItsParthPinjarkar/RANSOMWARE-ALERT-AUTOVAULT-)
[![Python](https://img.shields.io/badge/Python-3.12.10-blue?style=for-the-badge&logo=python)](requirements.txt)
[![Tests](https://img.shields.io/badge/Pytest-26%20Passed%20(87%25%20Cov)-00c853?style=for-the-badge)](#testing--security-verification)
[![Security](https://img.shields.io/badge/Bandit%20Med%2FHigh-0%20Issues-00c853?style=for-the-badge)](#testing--security-verification)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

> **Evidence & Safety Notice:** Every metric, benchmark, and API endpoint documented below traces directly to executable code, tests, or reproducible CLI runs in this repository (see [`CLAIMS.md`](CLAIMS.md)). Detection benchmarks use **100% synthetic/simulated file activity** (`ml/dataset.py`, `scripts/simulate_activity.py`). Containment defaults to `DEMO_MODE=True` so demos remain safe, reversible, and non-destructive.

---

## 1. Overview & Problem Solved

Signature-only endpoint defenses miss novel ransomware strains, while naive static entropy rules trigger false alerts during legitimate ZIP archival or IDE build bursts.

**AutoVault** monitors workspace I/O behavior in real time using three causal signals—**Shannon byte entropy**, **I/O velocity**, and **extension churn**—and classifies threats using a session-split trained **XGBoost + Isolation Forest** ensemble exposed identically over:
1. A real-time **WebSocket SOC Agent (`ws://localhost:8765`)** + **Cyberpunk SOC Dashboard (`http://localhost:8080/dashboard/`)**
2. A **FastAPI Security, Vault Scanner & SecOps Playbook API (`http://127.0.0.1:8000`)** (`/api/v1/security/analyze`, `/api/v1/security/scan-folder`, `/api/v1/security/metrics`, `/api/v1/ask` pre-seeded with `ws_secops` MITRE ATT&CK T1486 runbooks)
3. A **hardened MCP Forensics Server (`mcp-server/`)** providing path-sandboxed tools & incident playbooks (`skills/*/SKILL.md`)

For full verification status and comparison against Hack2Skill/PromptWars judging rubrics, see [`CLAIMS.md`](CLAIMS.md) and [`HACK2SKILL_READINESS.md`](HACK2SKILL_READINESS.md).

---

## 2. Verified Feature Matrix

| Capability | Module / Entry Point | Status |
| :--- | :--- | :--- |
| **One-Command Startup** | `python run.py` (`ws://:8765`, dual-stack UI `http://:8080`, FastAPI `http://:8000`) | **Verified** |
| **Safe Path & Bounded Entropy** | `agent/security_utils.py` (`resolve_safe_path`, 10 MB cap, token redaction) | **Verified** |
| **Behavioral FileWatcher** | `agent/watchdog_monitor.py` (causal entropy, 60s I/O velocity, `.locked/.enc` churn) | **Verified** |
| **ML Ensemble & Baseline** | `ml/dataset.py`, `ml/train.py`, `ml/evaluate.py`, `agent/brain.py` | **Verified (Simulated Data)** |
| **FastAPI Threat & Folder Scan API** | `app/main.py` (`/api/v1/security/analyze`, `/scan-folder`, `/metrics`, `ws_secops`) | **Verified** |
| **Reversible Containment (`DEMO_MODE`)** | `agent/enforcer.py` (self-PID guard) + `agent/vault.py` deterministic snapshot CID | **Verified (`DEMO_MODE=True`)** |
| **SOC Dashboard & Console** | `dashboard/`, `index.html`, `main.js`, `src/App.jsx` | **Verified (Static/Build/Lint)** |
| **MCP Security Forensics** | `mcp-server/{server,forensics,threat_intel,network_monitor}.py` | **Verified (Security Suite)** |
| **Live Polygon Amoy / Pinata Sync** | `contracts/AutoVaultRecovery.sol`, `agent/vault.py` (`DEMO_MODE=False`) | **Not Verified Live** (needs testnet MATIC/keys) |

---

## 3. Architecture Diagram

```mermaid
flowchart TB
    Sim["Harmless Simulator<br/>scripts/simulate_activity.py"] --> VaultDir["Monitored Sandbox<br/>(./agent/test_vault)"]
    VaultDir --> Watcher["FileWatcher<br/>agent/watchdog_monitor.py<br/>Entropy + I/O + Churn"]
    Watcher --> Brain["ThreatBrain Ensemble<br/>agent/brain.py<br/>XGBoost + IsolationForest + Guardrails"]
    Brain --> AgentWS["WebSocket Agent<br/>ws://localhost:8765"]

    AgentWS <-->|"Telemetry / Alerts / Actions"| SOC["Cyberpunk SOC UI<br/>http://localhost:8080/dashboard/"]
    AgentWS -->|"DEMO_MODE=True"| Enforcer["Enforcer (Self-PID Guard)<br/>+ Vault Snapshot"]

    FastAPI["FastAPI Security API (http://127.0.0.1:8000)"] --> Brain
    FastAPI --> Scanner["/api/v1/security/scan-folder<br/>(ALLOWED_BASE_DIR Sandbox)"]
    FastAPI --> SecOpsRAG["Hybrid BM25+TF-IDF RRF<br/>ws_secops MITRE T1486 Playbooks"]
    StudioUI["SecOps Studio (index.html / src/App.jsx)"] <-->|"REST JSON"| FastAPI
```

---

## 4. AI/ML Methodology & Prompt/Agent Engineering Strategy

### A. Behavioral ML Pipeline (`ml/`)
- **100% Simulated Dataset Disclosure (`ml/dataset.py`)**: `120` independent simulated sessions × `20` causal steps = **`2,400` rows** (`60` benign sessions including high-entropy ZIP archival and IDE saves; `60` ransomware burst, stealth slow, and churn-first archetypes).
- **Zero-Leakage Session Split (`split_by_session`)**: Disjoint session IDs across **`72` train** (`1,440` rows), **`24` validation** (`480` rows), and **`24` held-out test sessions** (`480` rows: `272` benign, `208` attack). Features at step `t` depend strictly on observations `<= t`.
- **Rule Baseline vs ML Models (`python -m ml.evaluate` on held-out test split)**:

| Model | Precision | Recall | F1 | ROC-AUC | FPR | FNR | Confusion Matrix (`TN/FP/FN/TP`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Rule Baseline** | `0.9724` | `0.8462` | `0.9049` | `0.9792` | `0.0184` | `0.1538` | `267 / 5 / 32 / 176` |
| **Isolation Forest** *(benign-only train, thr=`0.07`)* | `0.9567` | **`0.9567`** | `0.9567` | `0.9815` | `0.0331` | **`0.0433`** | `263 / 9 / 9 / 199` |
| **XGBoost Classifier** *(n_jobs=`1`, thr=`0.5`)* | **`0.9801`** | `0.9471` | **`0.9633`** | **`0.9949`** | **`0.0147`** | `0.0529` | **`268 / 4 / 11 / 197`** |

- **Latency & Resource Footprint (`python -m scripts.benchmark`)** on `Windows-10-10.0.19045-SP0` (`8` logical cores, `15.9 GB` RAM, Python `3.12.10`):
  - Single-event inference (`500` runs): mean `24.536 ms` · p50 `19.0903 ms` · p95 `47.2536 ms` · max `125.6185 ms`
  - Simulated burst detection: `456.69 ms` (`~190 ms` in `scripts/run_demo_e2e.py`), memory `164.5 -> 165.09 MB` RSS

### B. Agentic & Prompt Engineering Architecture
- **Citation-Validated SecOps RAG (`app/generation/citation_validator.py`)**: Grounds playbook queries (`ws_secops`) strictly against retrieved document chunks and verifies citation integrity before emitting answers.
- **Role-Scoped Security Skills (`skills/`) & MCP Forensics (`mcp-server/`)**: Incident response (`skills/incident-response/SKILL.md`), forensic analysis (`skills/forensic-analysis/SKILL.md`), and threat hunting (`skills/threat-hunting/SKILL.md`) define severity tiers (`P1–P3`), human-approval gates (`execute_lockdown`, `block_network`), and path-sandboxed tool usage.
- **Verification-Driven Guardrails**: Every numeric claim, model boundary, and security check is audited in [`CLAIMS.md`](CLAIMS.md), preventing hallucinated metrics or unsafe destructive containment.

---

## 5. Tech Stack

- **Python `3.12.10`**: `fastapi==0.165.2`, `uvicorn==0.52.4`, `pydantic==2.12.5`, `websockets==16.1.1`, `xgboost==3.4.1`, `scikit-learn==1.9.0`, `numpy==2.4.6`, `scipy==1.15.3`, `joblib==1.6.0`, `psutil==7.2.2`, `web3==8.0.0`, `requests==2.34.2`, `mcp==2.2.0`
- **Frontend**: Vanilla ES Modules + Chart.js (`dashboard/`), React `19` + Vite `8.4.1` (`src/App.jsx`), `oxlint`
- **QA & Security**: `pytest==9.1.1`, `pytest-cov==7.1.0`, `httpx==0.28.1`, `bandit`, `mypy==2.4.0`, `npm audit`

---

## 6. Installation, Demo & One-Command Launch

```bash
git clone https://github.com/ItsParthPinjarkar/RANSOMWARE-ALERT-AUTOVAULT-.git
cd RANSOMWARE-ALERT-AUTOVAULT-

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate

pip install -r requirements.txt
npm install
cp .env.example .env
```

**1. Train ML weights & run reproducible E2E demo (~1.2 seconds):**
```bash
python -m ml.train
python -m scripts.run_demo_e2e
```

**2. Launch the full stack with one command:**
```bash
python run.py
```
- **Cyberpunk SOC Dashboard:** `http://localhost:8080/dashboard/`
- **Main Console & SecOps Studio:** `http://localhost:8080/`
- **FastAPI OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Offline Single-File UI Preview:** open [`dashboard/dashboard_standalone.html`](dashboard/dashboard_standalone.html) directly in a browser.

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for environment variable docs, Docker Compose, and optional Polygon Amoy setup.

---

## 7. API & WebSocket Reference

### FastAPI REST Endpoints (`http://127.0.0.1:8000`)

All `4xx`/`5xx` errors return structured JSON: `{"detail": ..., "error": {"code": <int>, "message": <str>, ...}}`.

| Method & Endpoint | Description | Request Payload / Query | Status Codes |
| :--- | :--- | :--- | :--- |
| `GET /` | Service info & doc links | _None_ | `200` |
| `GET /health` | Liveness status | _None_ | `200` |
| `POST /api/v1/security/analyze` | Score behavioral telemetry with `ThreatBrain` | `{"entropy": 0..8, "io_velocity": >=0, "extension_churn": >=0}` | `200`, `422` |
| `POST /api/v1/security/scan-folder` | Path-sandboxed directory entropy & threat scan (`<=500` files) | `{"folder": str}` (inside `ALLOWED_BASE_DIR`) | `200`, `400`, `403`, `404`, `422` |
| `GET /api/v1/security/metrics` | Latest `ml/metrics_report.json` & `benchmark_report.json` | _None_ | `200`, `404` |
| `GET /api/v1/workspaces` | List workspaces (`ws_secops`, `ws_default`) | _None_ | `200` |
| `POST /api/v1/workspaces` | Create workspace | `{"name": str, "description"?: str}` | `200`, `422` |
| `POST /api/v1/documents` | Ingest & index document chunks | `{"workspace_id", "filename", "content", "file_type"}` | `200`, `400`, `404`, `422` |
| `POST /api/v1/search` | Hybrid BM25+TF-IDF / BM25 / Vector search | `{"workspace_id", "query", "top_k": 1..50, "search_type"}` | `200`, `404`, `422` |
| `POST /api/v1/ask` | Grounded QA + citation validation | `{"workspace_id", "query", "top_k": 1..20, "search_type"}` | `200`, `404`, `422` |
| `GET /api/v1/logs` | Recent request traces (capped at `1,000`) | `?limit=1..500` | `200`, `422` |

### WebSocket Protocol (`ws://localhost:8765`)
- Origin-validated (`ALLOWED_ORIGINS`), `4 KB` frame limit, optional `token` check when `WS_AUTH_TOKEN` is set.
- Actions: `{"action": "simulate_attack" | "manual_snapshot" | "lockdown" | "reset"}`.

---

## 8. Testing & Security Verification

```bash
python -m pytest --cov=agent --cov=app --cov=ml --cov=eval --cov=scripts --cov-report=term-missing --cov-fail-under=80 -v
python -m ml.evaluate
python -m eval.run_eval
python -m scripts.run_demo_e2e
python -m bandit -r agent/ app/ mcp-server/ ml/ scripts/ run.py -ll
python -m mypy app ml
npm run lint
npm run build
npm audit
```

**Latest Verified Results (Branch `main`):**
- **`pytest`**: **26 passed in 20.81s** (`87%` total line coverage [`86.51%`] across `1,638` statements; `ml.dataset` 100%, `agent.security_utils` 100%, `app.retrieval.hybrid_reranker` 99%, `app.models.schemas` 97%, `app.main` 95%, `agent.watchdog_monitor` 95%, `agent.ransim` 92%, `agent.brain` 87%)
- **`mypy app ml`**: `0` errors across `11` source files
- **`bandit -r ... -ll`**: `0` Medium / `0` High severity issues across `3,324` lines (`0` skipped)
- **`oxlint` & `vite build`**: `0` warnings/errors; production bundle built in `130 ms`
- **`npm audit`**: `0` vulnerabilities
- **CI Workflow**: Configured in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) targeting `main` (`pytest --cov-fail-under=80`, `ml.evaluate`, `eval.run_eval`, `scripts.run_demo_e2e`, `mypy`, `bandit -ll`, `pip-audit`, `oxlint`, `vite build`, `npm audit`).

---

## 9. Sample Verified Output (`python -m scripts.run_demo_e2e`)

```text
[1/5] Loaded model artifact: threat_models_v1.joblib
      Brain active: XGBoost+IsolationForest (xgb_thr=0.5, iso_thr=0.07)
[2/5] Simulating benign workspace activity in sandbox: autovault_e2e_bzkggwjm
      Benign files=8 | entropy=4.72 | io_vel=8 | churn=0 | verdict=NORMAL (xgb_prob=0.0009)
[3/5] Simulating high-entropy ransomware-pattern burst (harmless .locked test files)...
      Attack files=6 | entropy=7.83 | io_vel=14 | churn=6 | verdict=CRITICAL (xgb_prob=0.9988, detect_time=189.61 ms)
[4/5] Taking reversible vault snapshot & logging audit trail (DEMO_MODE)...
      Snapshot CID=QmDemo5ae01b5e6b9a3b83d3c5 | Demo TX=0xf11e... | Enforcer={'suspended': True, 'network_blocked': True, 'simulated': True}
[5/5] E2E demo completed cleanly in 1024.52 ms.
```

---

## 10. Limitations & Future Scope

- **Simulated Dataset:** ML metrics measure performance on parametric simulated traces (`ml/dataset.py`), not live malware detonation in a kernel sandbox.
- **Polling Directory Monitor:** `FileWatcher` uses `200 ms` polling rather than OS kernel ETW / eBPF `fanotify` hooks.
- **Demo Blockchain Mode:** Polygon Amoy & Pinata default to `DEMO_MODE=True` until testnet credentials are supplied.
- **Live Browser Screenshots / Video:** Static build, lint, and WS/API integration tests pass; interactive browser walkthroughs (`python run.py` + `http://localhost:8080/dashboard/`) should be recorded on a desktop session with a live browser window before portal submission.

---

## Governance & License

- [`HACK2SKILL_READINESS.md`](HACK2SKILL_READINESS.md) — Official Hack2Skill & PromptWars rubric analysis, honest scores, and pitch outline
- [`CLAIMS.md`](CLAIMS.md) — Baseline & final feature verification ledger
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Environment, Docker, and testnet setup
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — Development & quality gate rules
- [`LICENSE`](LICENSE) — MIT License
