#!/usr/bin/env python3
"""Reproducible simulated file-activity generator for AutoVault demos and tests.

Never encrypts real user files; writes deterministic harmless sample files
and reversible simulated `.locked` payloads strictly inside `--folder`.

Usage:
  python -m scripts.simulate_activity --folder ./agent/test_vault --mode mixed --seed 42
"""

from __future__ import annotations

import argparse
import os
import random
from pathlib import Path
from typing import Dict


def generate_benign_files(folder: Path, count: int = 8, seed: int = 42) -> int:
    """Create reproducible normal text/JSON files inside folder."""
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    extensions = [".txt", ".md", ".json", ".log", ".csv"]
    created = 0
    for idx in range(count):
        ext = extensions[idx % len(extensions)]
        path = folder / f"sample_{idx:02d}{ext}"
        lines = [
            f"AutoVault benign simulation file #{idx} (seed={seed})",
            f"Record token: {rng.randint(1000, 9999)}",
            "Standard structured operational policy text.",
        ]
        path.write_text("\n".join(lines), encoding="utf-8")
        created += 1
    return created


def generate_simulated_attack(folder: Path, count: int = 6, seed: int = 42) -> int:
    """Create reproducible high-entropy `.locked` test files inside folder."""
    folder.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    created = 0
    for idx in range(count):
        target = folder / f"sample_{idx:02d}.locked"
        payload = bytes(rng.randrange(0, 256) for _ in range(1024))
        target.write_bytes(payload)
        created += 1
    return created


def run_activity_scenario(folder: str | Path, mode: str = "mixed", seed: int = 42) -> Dict[str, int]:
    """Run benign, attack, or mixed reproducible simulation inside folder."""
    target = Path(folder)
    summary = {"benign_files": 0, "attack_files": 0}
    if mode in ("benign", "mixed"):
        summary["benign_files"] = generate_benign_files(target, count=8, seed=seed)
    if mode in ("attack", "mixed"):
        summary["attack_files"] = generate_simulated_attack(target, count=6, seed=seed + 1)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Reproducible simulated file-activity generator")
    parser.add_argument("--folder", default="./agent/test_vault", help="Target simulation directory")
    parser.add_argument("--mode", choices=["benign", "attack", "mixed"], default="mixed")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    res = run_activity_scenario(args.folder, mode=args.mode, seed=args.seed)
    print(f"Simulated activity complete in {os.path.abspath(args.folder)}: {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
