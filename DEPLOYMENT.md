# AutoVault Deployment Guide

This guide covers running AutoVault locally in safe simulation mode, configuring optional external services, and building production frontend assets.

---

## 1. Prerequisites

- **Python**: `3.12+` (verified on Python `3.12.10` on Windows 10)
- **Node.js / npm**: Node `18+` (for Vite `8.4.1` frontend build and `oxlint`)
- **Hardware Baseline**: Tested on an 8-core / 15.9 GB RAM Windows workstation; ML inference consumes `< 166 MB` RSS

---

## 2. Environment Configuration

Copy `.env.example` to `.env` (never commit `.env`):

```bash
cp .env.example .env
```

Key environment variables read by `agent/config.py`, `run.py`, and `app/main.py`:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `WATCH_FOLDER` | `./agent/test_vault` | Monitored sandbox directory for `FileWatcher` |
| `ENTROPY_THRESHOLD` | `7.8` | Fallback Shannon entropy threshold (`0.0`–`8.0` bits) |
| `IO_VELOCITY_THRESHOLD` | `50` | Events-per-minute alert threshold |
| `WS_HOST` | `localhost` | WebSocket agent bind host |
| `WS_PORT` | `8765` | WebSocket agent bind port |
| `WS_AUTH_TOKEN` | _(unset)_ | Optional shared token required for WebSocket actions if exposed beyond localhost |
| `WEB_PORT` | `8080` | Dual-stack IPv4+IPv6 static web server port (`run.py`) |
| `API_HOST` | `127.0.0.1` | FastAPI Uvicorn bind host |
| `API_PORT` | `8000` | FastAPI Uvicorn bind port |
| `ALLOWED_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://127.0.0.1:5173` | Explicit CORS & WebSocket allowed origins |
| `ALLOWED_BASE_DIR` | `.` | Root directory sandbox for `resolve_safe_path()` |
| `DEMO_MODE` | `True` | `True` = safe simulated containment & local mock IPFS/Polygon logs; `False` = live Pinata/RPC & process suspension |
| `PINATA_API_KEY` / `PINATA_SECRET` | _(empty)_ | Optional Pinata IPFS pinning credentials (used only when `DEMO_MODE=False`) |
| `RPC_URL` / `CONTRACT_ADDRESS` / `PRIVATE_KEY` | Amoy RPC | Optional Polygon Amoy Web3 recovery contract config (used only when `DEMO_MODE=False`) |

> **Safety Warning**: Keep `DEMO_MODE=True` for hackathons, CI, and local demos. Setting `DEMO_MODE=False` enables OS-level `psutil` process suspension and real Web3 transactions.

---

## 3. One-Command Local Startup (Recommended)

1. Install pinned Python dependencies and train the local ML model artifact (`ml/artifacts/threat_models_v1.joblib`, excluded from git):

   ```bash
   pip install -r requirements.txt
   python -m ml.train
   ```

2. Launch all three local runtimes (WebSocket Agent on `:8765`, Static Dual-Stack Web UI on `:8080`, FastAPI on `:8000`) with a single command:

   ```bash
   python run.py
   ```

3. Open in your browser:
   - **Cyberpunk SOC Dashboard**: `http://localhost:8080/dashboard/`
   - **Integrated Console**: `http://localhost:8080/`
   - **FastAPI OpenAPI Docs**: `http://127.0.0.1:8000/docs`

4. Alternatively, open [`dashboard/dashboard_standalone.html`](dashboard/dashboard_standalone.html) directly from disk if you only want the offline UI preview (`OFFLINE (DEMO SIM)` mode).

---

## 4. Production Frontend Build (Vite / Vercel)

To build the static bundle verified by `vercel.json`:

```bash
npm install
npm run lint
npm run build
```

This generates `dist/` cleanly via Vite `8.4.1`. Note that live telemetry requires the Python backend (`agent/main.py` and/or `app/main.py`) running locally or behind a TLS reverse proxy with `ALLOWED_ORIGINS` and `WS_AUTH_TOKEN` set.

---

## 5. FastAPI / Container Deployment

The repository includes `Dockerfile` and `docker-compose.yml` targeted at deploying the FastAPI backend (`app.main:app` on port `8000`):

```bash
docker compose up --build -d
```

For systemd / process supervisors on Linux/Windows hosts:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Place FastAPI behind Nginx/Caddy with TLS if exposing externally, and configure `ALLOWED_ORIGINS` strictly to your frontend origin(s).

---

## 6. Optional Smart Contract Deployment (`contracts/`)

`contracts/AutoVaultRecovery.sol` is verified by syntax and structure review but requires Hardhat and funded testnet MATIC to deploy live to Polygon Amoy:

```bash
cd contracts
cp .env.example .env   # Add your deployer PRIVATE_KEY and RPC_URL
npx hardhat run deploy.js --network polygonAmoy
```

Copy the resulting contract address into the root `.env` (`CONTRACT_ADDRESS=...`) only if transitioning from `DEMO_MODE=True` to live testnet verification.
