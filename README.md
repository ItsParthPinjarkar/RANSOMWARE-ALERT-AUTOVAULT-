# AutoVault — AI-Powered Ransomware Detection & Reversible Containment System

[![Branch](https://img.shields.io/badge/Branch-hack2skill--submission-00ffaa?style=for-the-badge)](https://github.com/ItsParthPinjarkar/RANSOMWARE-ALERT-AUTOVAULT-)
[![Python](https://img.shields.io/badge/Python-3.12.10-blue?style=for-the-badge&logo=python)](requirements.txt)
[![Tests](https://img.shields.io/badge/Pytest-22%20Passed%20(74%25%20Cov)-00c853?style=for-the-badge)](#testing--security-verification)
[![Security](https://img.shields.io/badge/Bandit%20Medium%2FHigh-0%20Issues-00c853?style=for-the-badge)](#testing--security-verification)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

> **Evidence & Safety Notice**: All metrics, benchmarks, and API behaviors documented in this README trace directly to executable code, tests, or reproducible CLI outputs in this repository (see [`CLAIMS.md`](CLAIMS.md)). Detection experiments use **100% synthetic/simulated file activity** (`ml/dataset.py`, `scripts/simulate_activity.py`). Live blockchain/IPFS calls and OS process suspension default to reversible simulation (`DEMO_MODE=True`).

---

## 1. Overview

**AutoVault** is a local-first behavioral ransomware detection prototype paired with a real-time Security Operations Center (SOC) dashboard, an MCP forensics server, a hybrid policy/security RAG backend, and optional Web3/IPFS recovery hooks.

Instead of relying solely on static file hashes, AutoVault monitors workspace file activity using three causal behavioral signals—**Shannon byte entropy**, **I/O velocity (events/min)**, and **suspicious extension churn**—and classifies windows with a trained **XGBoost + Isolation Forest** ensemble benchmarked against a transparent rule-based baseline.

For full transparency between implemented features, local simulation modes, and unverified external integrations, see [`CLAIMS.md`](CLAIMS.md).

---

## 2. Problem Statement & Proposed Solution

### Problem Statement
Modern ransomware strains mutate signatures rapidly and encrypt local directories within seconds. Relying strictly on signature matching misses zero-day encryption bursts, while static heuristic thresholds struggle to separate legitimate high-entropy workloads (e.g., ZIP archive extraction or IDE build writes) from encryption behavior.

### Proposed Solution
AutoVault implements a multi-stage behavioral telemetry and response loop inside an isolated workspace boundary:
1. **Real-Time Telemetry Extraction (`agent/watchdog_monitor.py`)**: Scans the monitored folder safely (bounded reads up to 10 MB per file via `agent/security_utils.py`), computing rolling Shannon entropy, 60-second I/O velocity, and ransom-extension churn (`{'.locked', '.enc', '.crypt', '.crypted', '.ransom', '.wncry'}`).
2. **ML Ensemble Scoring (`agent/brain.py`, `ml/`)**: Evaluates incoming telemetry frames with session-split trained **XGBoost** (supervised) and **Isolation Forest** (unsupervised anomaly detector trained strictly on benign sessions), sanitizing missing/malformed features and falling back safely to deterministic thresholds if model binaries are absent.
3. **Live SOC Telemetry & Manual Override (`agent/main.py`, `dashboard/`)**: Streams WebSocket telemetry (`ws://localhost:8765`) to the SOC dashboard (`http://localhost:8080/dashboard/`), supporting manual snapshot, simulated attack trigger, reversible containment lockdown, and reset controls.
4. **Reversible Containment & Audit Trail (`agent/enforcer.py`, `agent/vault.py`)**: In `DEMO_MODE=True`, containment never suspends host OS processes unintentionally (including explicit self-PID guards) and generates deterministic local mock IPFS CIDs and transaction receipts; optional live Pinata IPFS and Polygon Amoy Web3 RPC modes can be configured via `.env`.
5. **FastAPI Security & Policy Knowledge Service (`app/main.py`)**: Exposes live ML benchmark/evaluation telemetry (`/api/v1/security/metrics`), validated document ingestion/hybrid BM25+TF-IDF retrieval (`/api/v1/ask`), and bounded observability request logs (`/api/v1/logs`).

---

## 3. Key Features (Verified Implementation Status)

| Feature | Implementation | Status |
| :--- | :--- | :--- |
| **Single-Command Unified Stack** | `python run.py` starts WS Agent (`:8765`), dual-stack IPv4/IPv6 Web UI (`:8080`), FastAPI (`:8000`) | **Verified** |
| **Safe Shannon Entropy & Path Sandbox** | `agent/security_utils.py` (`resolve_safe_path`, 10 MB bounded file entropy) | **Verified** |
| **Behavioral Watcher** | `agent/watchdog_monitor.py` (`FileWatcher`) tracks entropy, 60s I/O velocity, extension churn | **Verified** |
| **Session-Split ML Ensemble** | `ml/dataset.py`, `ml/train.py`, `ml/evaluate.py`, `agent/brain.py` (`XGBoost` + `IsolationForest` + Rule baseline) | **Verified (Simulated Data)** |
| **Real-Time SOC WebSocket Console** | `agent/main.py` (`ws://localhost:8765`) + `dashboard/` & `index.html` with Origin & payload size guards | **Verified (Protocol & Lint/Build)** |
| **Reversible Containment (`DEMO_MODE`)** | `agent/enforcer.py` (self-PID guard) + `agent/vault.py` local snapshot/receipt simulation | **Verified (`DEMO_MODE=True`)** |
| **FastAPI RAG + Security Metrics API** | `app/main.py` with schema validation, 404/422 JSON error handlers, `/api/v1/security/metrics` | **Verified** |
| **MCP Security Forensics Server** | `mcp-server/server.py`, `forensics.py`, `threat_intel.py`, `network_monitor.py` | **Verified (Unit Security Tests)** |
| **Live Polygon Amoy / Pinata Cloud Sync** | `contracts/AutoVaultRecovery.sol`, `agent/vault.py` (`DEMO_MODE=False`) | **Not Verified Live** (no funded testnet key) |
| **Experimental Sandbox Modules** | `sandbox-scripts/*.py`, `scripts/generate_*.py` | **Experimental / Out of Core Path** |

---

## 4. Architecture Diagram

```mermaid
flowchart TB
    Sim["Harmless Activity Simulator<br/>scripts/simulate_activity.py"] --> VaultDir["Monitored Workspace<br/>(./agent/test_vault)"]
    VaultDir --> Watcher["FileWatcher Telemetry<br/>agent/watchdog_monitor.py<br/>Entropy + I/O Velocity + Ext Churn"]
    Watcher --> Brain["ThreatBrain ML Ensemble<br/>agent/brain.py<br/>XGBoost + IsolationForest + Fallback"]
    Brain --> AgentWS["AutoVault WebSocket Agent<br/>ws://localhost:8765<br/>(Origin &amp; Size Guards)"]

    AgentWS -- "Telemetry &amp; Threat Alerts" --> SOC["Cyberpunk SOC Dashboard<br/>http://localhost:8080/dashboard/"]
    SOC -- "Actions: simulate_attack / snapshot / lockdown / reset" --> AgentWS

    AgentWS -- "Threat Trigger / Manual Lockdown" --> Enforcer["Enforcer<br/>agent/enforcer.py<br/>(DEMO_MODE=True + Self-PID Guard)"]
    AgentWS -- "Clean Snapshot" --> Vault["BlockchainVault<br/>agent/vault.py<br/>(Local Mock / Optional Pinata + Polygon Amoy)"]

    FastAPI["FastAPI Backend (http://127.0.0.1:8000)<br/>app/main.py"] --> Metrics["/api/v1/security/metrics<br/>ml/metrics_report.json &amp; benchmark_report.json"]
    FastAPI --> RAG["Hybrid BM25 + TF-IDF RRF Search<br/>/api/v1/documents, /search, /ask"]
    MainUI["Main Console &amp; Studio<br/>index.html / src/App.jsx"] -- "HTTP JSON" --> FastAPI
    MainUI -- "WebSocket" --> AgentWS
```

---

## 5. Tech Stack

- **Backend & Agent**: Python `3.12.10`, FastAPI `0.128.8`, Uvicorn `0.52.4`, Pydantic `2.12.5`, WebSockets `16.1.1`, `psutil` `7.2.2`, MCP `2.2.0`
- **ML & Numerics**: `xgboost==3.4.1` (`n_jobs=1`), `scikit-learn==1.9.0` (`IsolationForest`, `StandardScaler`), `numpy==2.4.6`, `scipy==1.15.3`, `joblib==1.6.0`
- **Frontend**: HTML5, CSS3, Vanilla ES Modules (`dashboard/dashboard.js`, `main.js`), Chart.js (CDN with local fallback guard), Vite `8.4.1`, React `19` (`src/App.jsx`), `oxlint`
- **Testing & Security Tooling**: `pytest==9.1.1`, `pytest-cov==7.1.0`, `httpx==0.28.1`, `bandit`, `mypy==2.4.0`, `npm audit`
- **Optional Smart Contract / Storage**: Solidity `AutoVaultRecovery.sol`, `web3==8.0.0`, Pinata IPFS REST API (`requests==2.32.5`)

---

## 6. AI/ML Methodology & Verified Evaluation Results

### Dataset Disclosure (100% Simulated)
No public real-world ransomware kernel telemetry dataset is bundled or claimed. All training, validation, and test traces are **synthetically generated by [`ml/dataset.py`](ml/dataset.py)** (`generate_simulated_sessions(seed=42)`):
- **Size**: `120` independent simulated file-activity sessions × `20` causal steps = **`2,400` rows** (`~42%–43%` attack rows overall).
- **Classes**:
  - `60` **Benign** sessions across normal office edits, bulk reads, compressed ZIP archival bursts (high entropy without `.locked` churn), and IDE build saves.
  - `60` **Attack** sessions across fast burst encryption, stealth slow encryption, and extension-first churn archetypes.
- **Anti-Leakage Split (`split_by_session`)**: Strict disjoint **session-level** split into `72` train (`1,440` rows, `42.01%` attack), `24` validation (`480` rows, `42.71%` attack), and `24` held-out test sessions (`480` rows: `272` benign, `208` attack; `43.33%` attack). Every feature at step `t` is strictly causal (`<= t`).
- **Rule-Based Baseline (`ml/evaluate.py:rule_based_predict`)**: Flags an event when `extension_churn >= 3` or `entropy >= 7.8` or `(entropy >= 7.0 and io_velocity >= 50)`.

### Held-Out Test Set Metrics (Reproducible via `python -m ml.evaluate`)

Reproduce at any time with:
```bash
python -m ml.train
python -m ml.evaluate
```

Measured held-out test set results (`24` unseen sessions / `480` windows; saved in `ml/metrics_report.json`):

| Model | Precision | Recall (TPR) | F1 Score | ROC-AUC | FPR | FNR | Confusion Matrix (`TN / FP / FN / TP`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Rule-Based Baseline** | `0.9724` | `0.8462` | `0.9049` | `0.9792` | `0.0184` | `0.1538` | `267 / 5 / 32 / 176` |
| **Isolation Forest** *(benign-only train, thr=`0.07`)* | `0.9567` | **`0.9567`** | `0.9567` | `0.9815` | `0.0331` | **`0.0433`** | `263 / 9 / 9 / 199` |
| **XGBoost Classifier** *(n_jobs=`1`, thr=`0.5`)* | **`0.9801`** | `0.9471` | **`0.9633`** | **`0.9949`** | **`0.0147`** | `0.0529` | **`268 / 4 / 11 / 197`** |

> Both **Isolation Forest** (`0.9567` F1) and **XGBoost** (`0.9633` F1) outperform the simple rule baseline (`0.9049` F1) on unseen held-out test sessions. Because the underlying dataset is simulated, these figures benchmark separability on modeled attack archetypes rather than real malware strains in the wild.

### Runtime Latency & Resource Benchmark (`python -m scripts.benchmark`)

Measured on `Windows-10-10.0.19045-SP0` (`8` logical CPU cores, `15.9 GB` RAM, Python `3.12.10`, saved in `ml/benchmark_report.json`):
- **Single-Event Inference (`500` iterations)**: Mean `24.536 ms` · p50 `19.0903 ms` · p95 `47.2536 ms` · Max `125.6185 ms`
- **End-to-End Simulated File Burst Detection (`FileWatcher` + `ThreatBrain`)**: `456.69 ms` (`~190 ms` observed in `scripts/run_demo_e2e.py`)
- **Process Memory (RSS)**: `164.50 MB` before load -> `165.09 MB` after 500 inferences (`~0.59 MB` delta)

---

## 7. Detection Workflow

1. **Monitor**: `FileWatcher` initializes baseline entropy on `WATCH_FOLDER` (ignoring idle false alarms until activity occurs) and polls changes using bounded 10 MB reads.
2. **Featurize**: Computes rolling `[entropy, io_velocity, extension_churn]` strictly from past/present events.
3. **Sanitize & Infer**: `ThreatBrain.analyze()` clamps/replaces `NaN`, `Inf`, `None`, or out-of-range fields (returning `input_sanitized=True`), queries XGBoost + Isolation Forest (`n_jobs=1`), and assigns severity (`NORMAL`, `ELEVATED`, `HIGH`, `CRITICAL`) and action (`CONTINUE_MONITORING`, `INCREASE_MONITORING`, `INITIATE_LOCKDOWN`).
4. **Respond & Audit**: In `DEMO_MODE=True`, triggers reversible lockdown logging and a deterministic local vault snapshot CID without terminating host processes.

---

## 8. Installation, Configuration & Quick Start

### 1. Clone & Install Dependencies

```bash
git clone -b hack2skill-submission https://github.com/ItsParthPinjarkar/RANSOMWARE-ALERT-AUTOVAULT-.git
cd RANSOMWARE-ALERT-AUTOVAULT-

python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
npm install
```

### 2. Configure Environment

```bash
cp .env.example .env
```

All defaults in `.env.example` keep `DEMO_MODE=True` and bind services strictly to `localhost` / `127.0.0.1`. See [`DEPLOYMENT.md`](DEPLOYMENT.md) for variable details.

### 3. Train Local Model Weights & Run End-to-End Demo (< 10 seconds)

```bash
python -m ml.train
python -m scripts.run_demo_e2e
```

### 4. Start the Full Stack with One Command

```bash
python run.py
```

This launches:
- **WebSocket Security Agent**: `ws://localhost:8765`
- **Cyberpunk SOC Dashboard**: `http://localhost:8080/dashboard/`
- **Main Console / RAG UI**: `http://localhost:8080/`
- **FastAPI Backend & OpenAPI Docs**: `http://127.0.0.1:8000/docs`

> For a single-file offline preview of the Cyberpunk SOC UI (runs UI simulation mode without needing the agent running), open [`dashboard/dashboard_standalone.html`](dashboard/dashboard_standalone.html) in any browser.

---

## 9. API & WebSocket Reference

### FastAPI REST Endpoints (`http://127.0.0.1:8000`)

All HTTP `400`/`404`/`422`/`500` responses return structured JSON (`{"detail": ..., "error": {"code": <int>, "message": <str>, ...}}`).

| Method & Path | Purpose | Request Body / Query Params | Success (`200`) / Error Status Codes |
| :--- | :--- | :--- | :--- |
| `GET /` | Service discovery metadata | _None_ | `200` JSON service/docs/health URLs |
| `GET /health` | Service liveness check | _None_ | `200` `HealthCheckResponse` (`status`, `version`) |
| `GET /api/v1/workspaces` | List knowledge workspaces | _None_ | `200` `List[Workspace]` (pre-seeded with `ws_default`) |
| `POST /api/v1/workspaces` | Create workspace | `{"name": str (1..120), "description"?: str (<=500)}` | `200` `Workspace`; `422` validation error |
| `POST /api/v1/documents` | Ingest & chunk document | `{"workspace_id": str, "filename": str, "content": str (<=500k), "file_type": "txt"\|"md"\|"pdf"\|"json"\|"csv"\|"log"}` | `200` `{"doc_id", "filename", "chunks_created", "workspace_id"}`; `400` empty chunks; `404` unknown workspace; `422` traversal filename / invalid input |
| `POST /api/v1/search` | Hybrid / BM25 / Vector search | `{"workspace_id": str, "query": str (1..1000), "search_type": "hybrid"\|"vector"\|"bm25", "top_k": int (1..20)}` | `200` `List[SearchResultChunk]`; `404` unknown workspace; `422` invalid input |
| `POST /api/v1/ask` | Extractive grounded QA + citations | `GroundedAnswerRequest` (same shape as `/search`) | `200` `GroundedAnswerResponse`; `404` unknown workspace; `422` invalid input |
| `GET /api/v1/logs` | Query observability trace logs | Query param `limit` (`1..500`, default `50`) | `200` `List[SystemLogEntry]` (`deque` capped at 1,000); `422` invalid `limit` |
| `GET /api/v1/security/metrics` | Latest verified ML eval & latency JSON | _None_ | `200` `{"ml_evaluation": ..., "benchmark": ...}`; `404` if `ml/metrics_report.json` missing |

### WebSocket Agent Protocol (`ws://localhost:8765`)

- **Client -> Agent Actions** (max `4 KB` JSON payload; origin-checked against `ALLOWED_ORIGINS`; requires optional `token` field if `WS_AUTH_TOKEN` is set):
  - `{"action": "simulate_attack"}` — triggers harmless `.locked` test burst inside `WATCH_FOLDER`.
  - `{"action": "manual_snapshot"}` — triggers a vault snapshot and emits a `vault` message.
  - `{"action": "lockdown"}` — executes containment in `DEMO_MODE` (`enforcer` + `vault`) and emits `lockdown`.
  - `{"action": "reset"}` — resets agent threat state, recreates clean sandbox sample files, and emits `status`.
- **Agent -> Client Broadcasts**: JSON frames with `"type"` in `{"status", "telemetry", "threat", "vault", "lockdown", "error"}`.

---

## 10. Testing & Security Verification

Run the full verification suite:

```bash
# Unit, API, ML pipeline, FileWatcher, WebSocket, and Security tests + Coverage
python -m pytest --cov=agent --cov=app --cov=ml --cov=eval --cov=scripts --cov-report=term-missing -v

# Reproducible activity generator & full E2E pipeline
python -m scripts.simulate_activity --folder ./agent/test_vault --mode mixed --seed 42
python -m scripts.run_demo_e2e

# RAG retrieval/faithfulness threshold check
python -m eval.run_eval

# Static security scan & type checks
python -m bandit -r agent/ app/ mcp-server/ ml/ scripts/ run.py -ll
python -m mypy app ml

# Frontend lint, production bundle & vulnerability audit
npm run lint
npm run build
npm audit
```

**Latest Verified Results**:
- `pytest`: **22 passed** (`74%` line coverage across `agent/`, `app/`, `ml/`, `eval/`, `scripts/`, `1,551` statements)
- `eval.run_eval`: **PASS** (`Recall@5 1.0000`, `Faithfulness 0.8983`, `Citation Accuracy 1.0000`, `p95 Latency 1.00ms` across `4` golden queries)
- `bandit -r ... -ll`: **0 Medium / 0 High** severity issues across `3,211` lines (`0` skipped)
- `mypy app ml`: **0 errors** across `11` source files
- `npm run lint` (`oxlint`): **0 warnings, 0 errors** across `6` files
- `npm run build` (`vite build`): **PASS** (`dist/` built cleanly in `~229 ms`)
- `npm audit`: **0 vulnerabilities** (after upgrading Vite to `8.4.1`)
- `pip-audit`: _Blocked / timed out on external PyPI/OSV network lookup in the sandbox environment._

---

## 11. Sample Output from Actual Run (`python -m scripts.run_demo_e2e`)

```text
[1/5] Loaded model artifact: threat_models_v1.joblib
      Brain active: XGBoost+IsolationForest (xgb_thr=0.5, iso_thr=0.07)
[2/5] Simulating benign workspace activity in sandbox: autovault_e2e_bzkggwjm
      Benign files=8 | entropy=4.72 | io_vel=8 | churn=0 | verdict=NORMAL (xgb_prob=0.0009)
[3/5] Simulating high-entropy ransomware-pattern burst (harmless .locked test files)...
      Attack files=6 | entropy=7.83 | io_vel=14 | churn=6 | verdict=CRITICAL (xgb_prob=0.9988, detect_time=189.61 ms)
[4/5] Taking reversible vault snapshot & logging audit trail (DEMO_MODE)...
      Snapshot CID=QmDemo5ae01b5e6b9a3b83d3c5 | Demo TX=0xf11e44de08216a84a3dc905452a94c049862e0f016e38f20642575a0c11534cc | Enforcer={'suspended': True, 'network_blocked': True, 'pid': 17060, 'cid': 'QmDemo5ae01b5e6b9a3b83d3c5', 'simulated': True}
[5/5] E2E demo completed cleanly in 1024.52 ms.
```

> **Note on Browser Visual Verification**: Interactive Chrome DevTools click-through against `http://localhost:8080/` requires an active Chrome session with `chrome://inspect/#remote-debugging` enabled and could not attach inside the headless CLI workspace (`DevToolsActivePort` absent). Server startup (`python run.py` binding `:8765`, `:8080`, `:8000`), `vite build`, `oxlint`, inline HTML script parsing, and Python WebSocket/FastAPI protocol integration tests all pass cleanly.

---

## 12. Limitations & Future Scope

### Current Limitations
- **Simulated ML Dataset**: `ml/dataset.py` uses synthetic parametric traces; real-world ransomware benchmarks (e.g., against kernel/ETW traces or safe malware corpora in a detonated lab VM) have not yet been executed.
- **Polling Directory Monitor**: `agent/watchdog_monitor.py` polls workspace directories rather than hooking OS kernel minifilter / eBPF / ETW events, introducing sub-second polling delay (~190–460 ms in tests).
- **Local-First Single-Node State**: FastAPI workspace/chunk storage is in-memory (`app/main.py`) and Vault/IPFS/Polygon runs in `DEMO_MODE=True` by default until funded testnet keys and Pinata credentials are provisioned.
- **No End-to-End Live Browser Click-Through in Automated CI**: UI behavior is verified via static build/lint and backend WS/REST tests rather than Playwright browser automation yet.

### Future Scope
- Replace synthetic traces with labeled benign vs ransomware file-I/O telemetry collected inside an isolated malware detonation sandbox.
- Add kernel-level telemetry collectors (Windows ETW / Linux eBPF `fanotify`) alongside the portable directory watcher.
- Deploy `contracts/AutoVaultRecovery.sol` to Polygon Amoy testnet and publish verified transaction proofs.
- Add automated Playwright end-to-end UI tests covering full desktop and mobile button flows against live `run.py`.

---

## License & Project Governance

- [`CLAIMS.md`](CLAIMS.md) — Explicit feature & metric verification ledger
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Environment, Vite build, FastAPI & Hardhat deployment steps
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — Development workflow & security checks
- [`LICENSE`](LICENSE) — MIT License
