#!/usr/bin/env python3
"""Measure detection latency, CPU, and RAM usage using simulated file activity.

Usage:
  python -m scripts.benchmark
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import psutil

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "agent"))

from brain import ThreatBrain  # noqa: E402
from watchdog_monitor import FileWatcher  # noqa: E402
import ransim  # noqa: E402


def run_benchmark(iterations: int = 500) -> dict:
    proc = psutil.Process(os.getpid())
    brain = ThreatBrain()

    # 1. Per-sample ThreatBrain inference latency
    samples = [
        (3.6, 4, 0),
        (7.4, 15, 0),
        (4.8, 45, 0),
        (7.92, 85, 6),
        (5.2, 22, 4),
    ]
    inference_ms = []
    rss_before = proc.memory_info().rss / (1024 * 1024)
    proc.cpu_percent(interval=None)

    for i in range(iterations):
        ent, io_v, ch = samples[i % len(samples)]
        t0 = time.perf_counter()
        brain.analyze(ent, io_v, ch)
        inference_ms.append((time.perf_counter() - t0) * 1000.0)

    cpu_pct = proc.cpu_percent(interval=0.1)
    rss_after = proc.memory_info().rss / (1024 * 1024)

    # 2. End-to-end simulated file-activity detection latency (FileWatcher + ThreatBrain)
    tmp_vault = tempfile.mkdtemp(prefix="autovault_bench_")
    try:
        ransim.setup_test_vault(tmp_vault)
        watcher = FileWatcher(tmp_vault)
        watcher.start()
        time.sleep(0.35)

        t_attack = time.perf_counter()
        ransim.simulate_ransomware(tmp_vault, speed=0.02)
        detected_ms = None
        while time.perf_counter() - t_attack < 5.0:
            tel = watcher.get_telemetry()
            res = brain.analyze(tel["entropy"], tel["io_velocity"], tel["extension_churn"])
            if res["is_threat"]:
                detected_ms = (time.perf_counter() - t_attack) * 1000.0
                break
            time.sleep(0.05)
        watcher.stop()
    finally:
        shutil.rmtree(tmp_vault, ignore_errors=True)

    arr = np.asarray(inference_ms, dtype=np.float64)
    result = {
        "machine": {
            "os": platform.platform(),
            "processor": platform.processor(),
            "cpu_logical_cores": os.cpu_count(),
            "total_ram_gb": round(psutil.virtual_memory().total / (1024 ** 3), 2),
            "python_version": platform.python_version(),
        },
        "brain_status": brain.get_status(),
        "inference_latency_ms": {
            "iterations": iterations,
            "mean": round(float(np.mean(arr)), 4),
            "p50": round(float(np.percentile(arr, 50)), 4),
            "p95": round(float(np.percentile(arr, 95)), 4),
            "max": round(float(np.max(arr)), 4),
        },
        "simulated_attack_detection_ms": round(detected_ms, 2) if detected_ms is not None else None,
        "process_resources": {
            "rss_before_mb": round(rss_before, 2),
            "rss_after_mb": round(rss_after, 2),
            "cpu_percent_sample": round(float(cpu_pct), 2),
        },
    }
    return result


def main() -> int:
    report = run_benchmark()
    out_path = ROOT_DIR / "ml" / "benchmark_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
