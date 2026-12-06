#!/usr/bin/env python3
"""Reproducible End-to-End Pipeline Demo for AutoVault.

Runs the full detection and reversible containment workflow inside an isolated
temporary sandbox in under 5 minutes (typically ~2 seconds) using only harmless
simulated file activity:
  1. Loads (or trains if missing) versioned XGBoost + IsolationForest models.
  2. Starts FileWatcher on an isolated TemporaryDirectory.
  3. Generates reproducible benign file activity and scores baseline telemetry.
  4. Generates reproducible high-entropy `.locked` burst and detects the threat.
  5. Runs BlockchainVault demo snapshot and safe simulated Enforcer lockdown.
  6. Prints a structured summary report and exits cleanly with status 0.

Usage:
  python -m scripts.run_demo_e2e
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
AGENT_DIR = ROOT_DIR / "agent"
if str(AGENT_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from brain import ThreatBrain  # noqa: E402
import enforcer  # noqa: E402
from vault import BlockchainVault  # noqa: E402
from watchdog_monitor import FileWatcher  # noqa: E402
from ml.train import ARTIFACTS_DIR, MODEL_FILENAME, train_and_evaluate  # noqa: E402

MODEL_ARTIFACT = ARTIFACTS_DIR / MODEL_FILENAME
from scripts.simulate_activity import run_activity_scenario  # noqa: E402


def run_e2e_demo() -> dict:
    """Execute the full simulated detection and reversible containment pipeline."""
    t_start = time.perf_counter()

    # Ensure DEMO_MODE safety lock is enforced for demonstration
    os.environ.setdefault("DEMO_MODE", "True")

    if not MODEL_ARTIFACT.is_file():
        print("[1/5] Model artifact missing — training versioned models on simulated sessions...")
        train_and_evaluate(save_artifacts=True)
    else:
        print(f"[1/5] Loaded model artifact: {MODEL_ARTIFACT.name}")

    brain = ThreatBrain()
    vault = BlockchainVault()
    brain_status = brain.get_status()
    print(
        f"      Brain active: {brain_status['model']} "
        f"(xgb_thr={brain_status['xgb_threshold']}, iso_thr={brain_status['iso_threshold']})"
    )

    with tempfile.TemporaryDirectory(prefix="autovault_e2e_") as tmp_dir:
        sandbox = Path(tmp_dir)
        watcher = FileWatcher(str(sandbox))
        watcher.start()
        try:
            print(f"[2/5] Simulating benign workspace activity in sandbox: {sandbox.name}")
            benign_summary = run_activity_scenario(sandbox, mode="benign", seed=42)
            time.sleep(0.4)
            benign_tel = watcher.get_telemetry()
            benign_pred = brain.analyze(
                benign_tel["entropy"],
                benign_tel["io_velocity"],
                benign_tel["extension_churn"],
            )
            print(
                f"      Benign files={benign_summary['benign_files']} | "
                f"entropy={benign_tel['entropy']:.2f} | io_vel={benign_tel['io_velocity']} | "
                f"churn={benign_tel['extension_churn']} | verdict={benign_pred['threat_level']} "
                f"(xgb_prob={benign_pred['xgb_probability']})"
            )

            print("[3/5] Simulating high-entropy ransomware-pattern burst (harmless .locked test files)...")
            t_attack = time.perf_counter()
            attack_summary = run_activity_scenario(sandbox, mode="attack", seed=42)
            attack_tel = watcher.get_telemetry()
            attack_pred = brain.analyze(
                attack_tel["entropy"],
                attack_tel["io_velocity"],
                attack_tel["extension_churn"],
            )
            deadline = time.perf_counter() + 3.0
            while not attack_pred["is_threat"] and time.perf_counter() < deadline:
                time.sleep(0.1)
                attack_tel = watcher.get_telemetry()
                attack_pred = brain.analyze(
                    attack_tel["entropy"],
                    attack_tel["io_velocity"],
                    attack_tel["extension_churn"],
                )
            detect_ms = round((time.perf_counter() - t_attack) * 1000.0, 2)
            print(
                f"      Attack files={attack_summary['attack_files']} | "
                f"entropy={attack_tel['entropy']:.2f} | io_vel={attack_tel['io_velocity']} | "
                f"churn={attack_tel['extension_churn']} | verdict={attack_pred['threat_level']} "
                f"(xgb_prob={attack_pred['xgb_probability']}, detect_time={detect_ms} ms)"
            )

            if not attack_pred["is_threat"]:
                raise RuntimeError("E2E verification failed: simulated attack burst was not flagged as a threat.")

            print("[4/5] Taking reversible vault snapshot & logging audit trail (DEMO_MODE)...")
            cid = vault.take_snapshot(str(sandbox))
            tx_hash = vault.trigger_lockdown_contract(cid)
            lockdown_res = enforcer.execute_lockdown(os.getpid(), cid)
            print(f"      Snapshot CID={cid} | Demo TX={tx_hash} | Enforcer={lockdown_res}")

        finally:
            watcher.stop()

    total_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    report = {
        "status": "PASS",
        "total_duration_ms": total_ms,
        "detection_latency_ms": detect_ms,
        "benign_check": {
            "telemetry": benign_tel,
            "prediction": benign_pred,
        },
        "attack_check": {
            "telemetry": attack_tel,
            "prediction": attack_pred,
        },
        "containment": {
            "cid": cid,
            "tx_hash": tx_hash,
            "simulated_enforcer": lockdown_res,
        },
    }
    print(f"[5/5] E2E demo completed cleanly in {total_ms} ms.")
    return report


def main() -> int:
    report = run_e2e_demo()
    print("\n--- E2E JSON Summary ---")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
