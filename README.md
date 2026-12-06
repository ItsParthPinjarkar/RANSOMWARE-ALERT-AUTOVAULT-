<div align="center">

<a href="https://github.com/ItsParthPinjarkar/ransomware-alert">
  <img src="assets/hero-banner.svg" alt="AutoVault // Ransomware Alert — Animated Cyber Defense Hero Banner" width="100%" />
</a>

<br/>

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-00ffaa?style=for-the-badge&logo=python&logoColor=07090e&labelColor=0b1320)](pyproject.toml)
[![TrueForge 2.0](https://img.shields.io/badge/Harness-TrueForge_2.0-00e5ff?style=for-the-badge&logo=probot&logoColor=07090e&labelColor=0b1320)](trueforge-agent.yaml)
[![MCP Servers](https://img.shields.io/badge/MCP-4_Servers_%7C_23_Tools-c084fc?style=for-the-badge&logo=modelcontextprotocol&logoColor=07090e&labelColor=0b1320)](mcp-server/server.py)
[![Subagents](https://img.shields.io/badge/Subagents-5_Parallel-ffcc00?style=for-the-badge&logo=dependabot&logoColor=07090e&labelColor=0b1320)](trueforge-agent.yaml)
[![Sandbox](https://img.shields.io/badge/Sandbox-20_Daytona_Scripts-ff3366?style=for-the-badge&logo=docker&logoColor=ffffff&labelColor=0b1320)](sandbox-scripts/)
[![Blockchain](https://img.shields.io/badge/Vault-Polygon_%2B_IPFS-00ffaa?style=for-the-badge&logo=polygon&logoColor=07090e&labelColor=0b1320)](contracts/AutoVaultRecovery.sol)

<p align="center">
  <strong>Autonomous AI Security Operations Agent for Real-Time Ransomware Detection, Parallel Multi-Agent Forensics, Human-Gated Containment &amp; Blockchain Recovery</strong>
</p>

<p align="center">
  <a href="#-live-attack-simulation--telemetry">Live Telemetry</a> •
  <a href="#%EF%B8%8F-architecture--signal-routing">Architecture</a> •
  <a href="#-5-parallel-investigation-subagents">Subagents</a> •
  <a href="#-7-step-human-approval-workflow">Approvals</a> •
  <a href="#-23-mcp-tools-across-4-servers">MCP Tools</a> •
  <a href="#-daytona-sandbox--20-defense-scripts">Sandbox</a> •
  <a href="#-quick-start">Quick Start</a>
</p>

<img src="assets/stats-hud.svg" alt="AutoVault System Capabilities HUD" width="100%" />

</div>

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 🚨 What Ransomware Alert Does

Ransomware encrypts endpoints in minutes while traditional SOC pipelines take hours of manual triage. **Ransomware Alert** (powered by the **AutoVault** engine on **TrueForge 2.0**, `autovault-security-agent v3.0.0`) runs an autonomous defense loop:

1. **Monitors** file systems continuously via [`watchdog_monitor.py`](agent/watchdog_monitor.py) tracking Shannon entropy, I/O velocity, and extension churn.
2. **Detects** anomalies in real time with [`ThreatBrain`](agent/brain.py) (`scikit-learn` `IsolationForest`, 100 estimators) across `NORMAL`, `ELEVATED`, `HIGH`, and `CRITICAL` tiers.
3. **Investigates** threats concurrently by dispatching **5 specialized subagents** across process forensics, network C2 inspection, timeline reconstruction, MITRE threat hunting, and containment.
4. **Gates Irreversible Actions** with a **7-step workflow & 10 risk-scored rules (`P1`–`P4`)** before suspending processes or blocking firewall traffic via [`enforcer.py`](agent/enforcer.py).
5. **Preserves & Recovers** clean states through [`BlockchainVault`](agent/vault.py) using IPFS/Pinata snapshots and [`AutoVaultRecovery.sol`](contracts/AutoVaultRecovery.sol).
6. **Visualizes Everything Live** over WebSockets (`ws://localhost:8765`) inside a zero-dependency Cyberpunk SOC Dashboard ([`dashboard_standalone.html`](dashboard/dashboard_standalone.html)).

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## ⚡ Live Attack Simulation & Telemetry

<div align="center">
  <img src="assets/soc-live-simulation.gif" alt="AutoVault Live Kill-Chain Animation" width="100%" />
  <br/><br/>
  <img src="assets/telemetry-terminal.svg" alt="Real-Time Shannon Entropy Curve and Autonomous Incident Timeline" width="100%" />
</div>

- **Entropy Spike Trigger:** `ENTROPY_THRESHOLD=7.8` and `IO_VELOCITY_THRESHOLD=50` in [`agent/config.py`](agent/config.py)
- **Live WebSocket Telemetry:** [`agent/main.py`](agent/main.py) streams `telemetry`, `threat`, `lockdown`, and `log` frames to [`dashboard/dashboard.js`](dashboard/dashboard.js)
- **Safe Attack Replay:** [`agent/ransim.py`](agent/ransim.py) simulates ransomware encryption inside `./test_vault` for testing and demos

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 🏗️ Architecture & Signal Routing

<div align="center">
  <img src="assets/architecture-flow.svg" alt="AutoVault TrueForge Architecture and Live Data Flow" width="100%" />
</div>

<details>
<summary><strong>📐 Interactive Mermaid Architecture Diagram (Click to Expand)</strong></summary>

```mermaid
flowchart LR
    FW["FileWatcher\n(watchdog_monitor.py)"] -->|"entropy / IO / churn"| TB["ThreatBrain\n(IsolationForest)"]
    TB -->|"CRITICAL Alert"| TF["TrueForge 2.0 Harness\n(trueforge-agent.yaml v3.0.0)"]

    TF --> MCP1["autovault-mcp\n8 tools"]
    TF --> MCP2["autovault-network\n5 tools"]
    TF --> MCP3["autovault-forensics\n5 tools"]
    TF --> MCP4["autovault-threat-intel\n5 tools"]

    TF -->|"max_concurrent: 5"| SW["5 Parallel Subagents"]
    TF -->|"Code Mode"| SB["Daytona Sandbox\n20 Python Scripts"]
    TF -->|"P1-P4 Gate"| ENF["Enforcer\n(suspend + netsh block)"]
    TF -->|"CID + Lockdown"| CH["IPFS + AutoVaultRecovery.sol"]
    FW -.->|"ws://localhost:8765"| UI["Cyberpunk SOC Dashboard"]
```

</details>

### TrueForge Harness Capabilities (`trueforge-agent.yaml`)

| Capability | Implementation in Repo | Source |
| :--- | :--- | :--- |
| **Model & Routing** | `gpt-4o` (`temperature: 0.1`, `max_tokens: 16384`) with `gpt-4o-mini` fallback | [`trueforge-agent.yaml`](trueforge-agent.yaml) |
| **MCP Servers** | 4 MCP SDK v2 servers exposing **23 typed tools** | [`mcp-server/`](mcp-server/) |
| **Parallel Subagents** | 5 specialized subagents (`max_concurrent: 5`) with scoped tool sets | [`trueforge-agent.yaml`](trueforge-agent.yaml) |
| **Daytona Sandbox** | `python:3.10-slim` sandbox with Code Mode + **20 scripts** | [`sandbox-scripts/`](sandbox-scripts/) |
| **Human Approvals** | 10 risk-scored rules (`P1`–`P4`) across a 7-step execution workflow | [`trueforge-agent.yaml`](trueforge-agent.yaml) |
| **Dynamic Skills** | 4 conditional skill packs loaded by severity and investigation mode | [`skills/`](skills/) |
| **Context Engineering** | Smart compaction (`preserve_recent: 30`), deferred tools (`>50`), sandbox offloading (`>10k` tokens) | [`trueforge-agent.yaml`](trueforge-agent.yaml) |
| **Persistent Sessions** | SQLite-backed session state (`autovault-session`, auto-save every `30s`) | [`trueforge-agent.yaml`](trueforge-agent.yaml) |
| **Generative UI** | 6 SOC templates (`threat_card`, `forensics_report`, `approval_request`, `system_status`, `investigation_panel`, `playbook_executor`) | [`sandbox-scripts/generative_ui.py`](sandbox-scripts/generative_ui.py) |

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 🤖 5 Parallel Investigation Subagents

<div align="center">
  <img src="assets/subagent-swarm.svg" alt="5 Parallel Investigation Subagents Swarm" width="100%" />
</div>

| Subagent | Role | Assigned Tools | Skill Pack |
| :--- | :--- | :--- | :--- |
| `process-investigator` | Analyze suspicious processes, open files, and resource spikes | `investigate_process`, `analyze_file_iocs`, `check_known_malicious` | [`forensic-analysis`](skills/forensic-analysis/SKILL.md) |
| `network-analyzer` | Detect C2 channels, suspicious ports, and traffic anomalies | `get_network_connections`, `get_network_io`, `get_listening_ports`, `analyze_network`, `check_suspicious_connections` | [`threat-hunting`](skills/threat-hunting/SKILL.md) |
| `forensics-analyst` | Reconstruct modification timelines and diff snapshots | `analyze_file_deep`, `build_timeline`, `compare_snapshots`, `generate_forensic_report` | [`forensic-analysis`](skills/forensic-analysis/SKILL.md) |
| `threat-hunter` | Hunt ransomware indicators and map MITRE ATT&amp;CK IDs | `scan_directory`, `analyze_directory_threats`, `detect_ransomware`, `get_mitre_technique` | [`threat-hunting`](skills/threat-hunting/SKILL.md) |
| `incident-responder` | Coordinate snapshots, vault state, and final reports | `create_snapshot`, `get_vault_status`, `get_system_health`, `generate_forensic_report`, `generate_threat_report` | [`incident-response`](skills/incident-response/SKILL.md) |

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## ✅ 7-Step Human Approval Workflow

<div align="center">
  <img src="assets/approval-pipeline.svg" alt="7-Step Human-in-the-Loop Approval Pipeline" width="100%" />
</div>

<details>
<summary><strong>🛡️ View All 10 Risk-Scored Approval Rules (P1–P4)</strong></summary>

| Severity | Action | Risk Score | Approval Required | Timeout | Auto-Deny |
| :---: | :--- | :---: | :---: | :---: | :---: |
| 🔴 **P1** | `execute_lockdown` | `90` | Yes (Justification required) | `30s` | No |
| 🔴 **P1** | `terminate_process` | `75` | Yes (Justification required) | `60s` | No |
| 🟠 **P2** | `block_network` | `60` | Yes (Justification required) | `120s` | No |
| 🟠 **P2** | `isolate_system` | `55` | Yes (Justification required) | `90s` | No |
| 🟠 **P2** | `restore_files` | `50` | Yes (Justification required) | `120s` | No |
| 🟡 **P3** | `modify_firewall` | `30` | Yes | `300s` | Yes |
| 🟡 **P3** | `install_security_tool` | `25` | Yes | `300s` | Yes |
| 🟢 **P4** | `create_snapshot` | `10` | Auto-approved | — | — |
| 🟢 **P4** | `generate_report` | `5` | Auto-approved | — | — |
| 🟢 **P4** | `scan_directory` | `5` | Auto-approved | — | — |

</details>

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 🔧 23 MCP Tools Across 4 Servers

<details>
<summary><strong>1️⃣ Core Security — <code>autovault-mcp</code> (8 tools in <code>mcp-server/server.py</code>)</strong></summary>

| Tool | Purpose |
| :--- | :--- |
| `scan_directory` | Scan directory for high-entropy files, suspicious extensions, and rapid edits |
| `analyze_threat` | Run `IsolationForest` ML scoring on entropy, I/O velocity, and churn |
| `analyze_file` | Compute file entropy and ransomware risk indicators |
| `investigate_process` | Inspect process connections, open files, CPU, and memory |
| `create_snapshot` | Create IPFS snapshot CID for immutable backup |
| `get_vault_status` | Query blockchain vault state and latest CID/lockdowns |
| `get_system_health` | Return overall CPU, memory, disk, and monitoring health |
| `simulate_normal_activity` | Generate benign baseline files for controlled demonstrations |

</details>

<details>
<summary><strong>2️⃣ Network Monitor — <code>autovault-network</code> (5 tools in <code>mcp-server/network_monitor.py</code>)</strong></summary>

| Tool | Purpose |
| :--- | :--- |
| `get_network_connections` | List active network connections across sockets |
| `get_network_io` | Report network bytes/packets sent, received, and error counts |
| `get_listening_ports` | Enumerate listening ports mapped to owning processes |
| `analyze_network` | Analyze connection patterns for exfiltration or C2 anomalies |
| `check_suspicious_connections` | Flag connections matching suspicious port lists |

</details>

<details>
<summary><strong>3️⃣ Forensics — <code>autovault-forensics</code> (5 tools in <code>mcp-server/forensics.py</code>)</strong></summary>

| Tool | Purpose |
| :--- | :--- |
| `analyze_file_deep` | Generate MD5/SHA1/SHA256 hashes, chunk entropy maps, and full metadata |
| `build_timeline` | Reconstruct chronological file modification timeline |
| `detect_ransomware` | Detect mass encryption signatures across target directories |
| `compare_snapshots` | Diff pre-incident and post-incident snapshots |
| `generate_forensic_report` | Compile a structured digital forensics report |

</details>

<details>
<summary><strong>4️⃣ Threat Intelligence — <code>autovault-threat-intel</code> (5 tools in <code>mcp-server/threat_intel.py</code>)</strong></summary>

| Tool | Purpose |
| :--- | :--- |
| `analyze_file_iocs` | Scan files for indicators of compromise (IOCs) |
| `analyze_directory_threats` | Assess directory-wide threat indicators |
| `get_mitre_technique` | Look up MITRE ATT&amp;CK technique mappings (e.g. `T1486`) |
| `check_known_malicious` | Match MD5/SHA256 hashes against known malicious signatures |
| `generate_threat_report` | Produce comprehensive threat intelligence summary and recommendations |

</details>

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 🧪 Daytona Sandbox & 20 Defense Scripts

<div align="center">
  <img src="assets/innovations-matrix.svg" alt="13 Next-Gen Defense Modules Constellation" width="100%" />
</div>

<details>
<summary><strong>📜 View All 20 Python Scripts in <code>sandbox-scripts/</code></strong></summary>

| Category | Script | Capability |
| :--- | :--- | :--- |
| **Core Analysis** | [`entropy_analyzer.py`](sandbox-scripts/entropy_analyzer.py) | Shannon entropy calculation and byte-distribution maps |
| **Core Analysis** | [`log_analyzer.py`](sandbox-scripts/log_analyzer.py) | Security event log pattern matching |
| **Core Analysis** | [`report_generator.py`](sandbox-scripts/report_generator.py) | Automated forensic and incident report synthesis |
| **Core Analysis** | [`code_mode_orchestrator.py`](sandbox-scripts/code_mode_orchestrator.py) | Chain multiple MCP tool calls inside a single sandbox run |
| **Core Analysis** | [`generative_ui.py`](sandbox-scripts/generative_ui.py) | Render interactive threat cards, timelines, and approval panels |
| **Core Analysis** | [`predictive_analyzer.py`](sandbox-scripts/predictive_analyzer.py) | Pattern-based threat trajectory prediction |
| **Core Analysis** | [`playbook_executor.py`](sandbox-scripts/playbook_executor.py) | Step-by-step automated incident response playbooks |
| **Next-Gen AI** | [`self_healing.py`](sandbox-scripts/self_healing.py) | Automated file restoration from blockchain-verified IPFS snapshots |
| **Next-Gen AI** | [`red_team.py`](sandbox-scripts/red_team.py) | Autonomous AI Red Team vs Blue Team adversarial simulations |
| **Next-Gen AI** | [`nl_threat_intel.py`](sandbox-scripts/nl_threat_intel.py) | Natural-language threat intelligence querying |
| **Next-Gen AI** | [`self_learning.py`](sandbox-scripts/self_learning.py) | Post-incident adaptive security model evolution |
| **Next-Gen AI** | [`predictive_defense.py`](sandbox-scripts/predictive_defense.py) | Early-warning pre-encryption ransomware defense |
| **Next-Gen AI** | [`agent_memory.py`](sandbox-scripts/agent_memory.py) | Episodic, semantic, procedural, and working agent memory |
| **Next-Gen AI** | [`digital_twin.py`](sandbox-scripts/digital_twin.py) | Virtual environment replica for safe defense validation |
| **Next-Gen AI** | [`federated_learning.py`](sandbox-scripts/federated_learning.py) | Privacy-preserving multi-node threat learning |
| **Next-Gen AI** | [`knowledge_graph.py`](sandbox-scripts/knowledge_graph.py) | Semantic graph reasoning over threat indicators |
| **Next-Gen AI** | [`adversarial_robustness.py`](sandbox-scripts/adversarial_robustness.py) | Hardening detection pipelines against adversarial evasion |
| **Next-Gen AI** | [`recursive_self_improvement.py`](sandbox-scripts/recursive_self_improvement.py) | Automated iterative optimization of defense heuristics |
| **Next-Gen AI** | [`collective_intelligence.py`](sandbox-scripts/collective_intelligence.py) | Multi-agent consensus and swarm threat evaluation |
| **Next-Gen AI** | [`neuromorphic_security.py`](sandbox-scripts/neuromorphic_security.py) | Spiking-neural-network inspired ultra-low-latency detection |

</details>

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 🚀 Quick Start

<div align="center">
  <img src="assets/quickstart-terminal.svg" alt="Quick Start CLI Execution" width="100%" />
</div>

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/ItsParthPinjarkar/ransomware-alert.git
cd ransomware-alert

# Agent & MCP server Python dependencies
pip install -r agent/requirements.txt
pip install -r mcp-server/requirements.txt

# Frontend / dashboard tooling
npm install
```

### 2. Run Interactive Demos
```bash
# Core TrueForge workflow (monitoring -> simulation -> lockdown -> IPFS recovery)
python demo.py

# End-to-end TrueForge showcase (5 subagents, sandbox, approval workflow, reporting)
python demo_advanced.py

# Next-gen defense modules showcase
python demo_innovation.py

# Full orchestration showcase
python demo_mega.py
```

### 3. Launch Live Agent & Cyberpunk SOC Dashboard
```bash
# Terminal 1: Start the monitoring agent + WebSocket server (ws://localhost:8765)
cd agent
python main.py
```
Then open [`dashboard/dashboard_standalone.html`](dashboard/dashboard_standalone.html) directly in your browser (zero dependencies), or launch the TrueForge setup via [`setup-trueforge.sh`](setup-trueforge.sh):
```bash
bash setup-trueforge.sh
```

### 4. Search API, Evaluation Suite & Docker Stack
```bash
# Install package & dev tools, run pytest & evaluation suite (via Makefile)
make install
make test
make eval

# Or start the FastAPI backend & React UI via Docker Compose
docker compose up --build
```

<img src="assets/divider-pulse.svg" alt="" width="100%" />

## 📁 Project Structure

```text
ransomware-alert/
├── agent/                         # Core real-time monitoring & response agent
│   ├── main.py                    # WebSocket telemetry server & defense loop
│   ├── brain.py                   # IsolationForest ML anomaly detector
│   ├── watchdog_monitor.py        # Entropy, I/O velocity & extension churn watcher
│   ├── enforcer.py                # Process suspension & Windows firewall lockdown
│   ├── vault.py                   # IPFS / Pinata snapshots & Polygon contract client
│   ├── ransim.py                  # Safe ransomware behavior simulator
│   └── config.py                  # Environment-driven configuration
├── mcp-server/                    # 4 MCP SDK v2 Servers (23 Tools)
│   ├── server.py                  # autovault-mcp (8 core security tools)
│   ├── network_monitor.py         # autovault-network (5 network tools)
│   ├── forensics.py               # autovault-forensics (5 forensic tools)
│   ├── threat_intel.py            # autovault-threat-intel (5 threat-intel tools)
│   └── SKILL.md                   # Core security monitoring skill
├── skills/                        # Conditional TrueForge skill packs
│   ├── incident-response/SKILL.md
│   ├── threat-hunting/SKILL.md
│   └── forensic-analysis/SKILL.md
├── sandbox-scripts/               # 20 Daytona sandbox analysis & AI defense scripts
├── dashboard/                     # Cyberpunk SOC Dashboard (standalone & modular)
├── contracts/                     # Solidity recovery contract (AutoVaultRecovery.sol) & deploy.js
├── app/                           # FastAPI Hybrid Search + Grounded Citation backend
├── eval/                          # Retrieval & grounding evaluation runner
├── src/                           # Vite + React frontend workspace
├── tests/                         # Pytest API & pipeline tests
├── assets/                        # Animated SVGs & live simulation GIF for README
├── trueforge-agent.yaml           # TrueForge 2.0 Agent definition (v3.0.0)
├── setup-trueforge.sh             # Automated setup script
├── Makefile                       # install, run, test, lint, format, eval, docker targets
├── Dockerfile & docker-compose.yml
└── demo*.py                       # demo.py, demo_advanced.py, demo_innovation.py, demo_mega.py
```

<details>
<summary><strong>⚙️ Environment Variables & CI / Code Review Configuration</strong></summary>

### Environment Variables ([`agent/config.py`](agent/config.py) & [`contracts/.env.example`](contracts/.env.example))
```bash
WATCH_FOLDER=./test_vault
ENTROPY_THRESHOLD=7.8
IO_VELOCITY_THRESHOLD=50
WS_HOST=localhost
WS_PORT=8765
PINATA_API_KEY=
PINATA_SECRET=
RPC_URL=https://rpc-amoy.polygon.technology
CONTRACT_ADDRESS=
PRIVATE_KEY=
DEMO_MODE=True
```

### Automated CI & Code Review
- **CI Workflow:** [`.github/workflows/ci.yml`](.github/workflows/ci.yml)
- **PR-Agent / Qodo Review:** [`.github/workflows/pr-agent.yml`](.github/workflows/pr-agent.yml) & [`.pr_agent.toml`](.pr_agent.toml)
- **Setup & Guidelines:** [`QODO_SETUP.md`](QODO_SETUP.md) & [`CONTRIBUTING.md`](CONTRIBUTING.md)

</details>

<br/>

<div align="center">
  <img src="assets/footer-wave.svg" alt="AutoVault // Ransomware Alert — Autonomous Cyber Defense" width="100%" />
</div>
