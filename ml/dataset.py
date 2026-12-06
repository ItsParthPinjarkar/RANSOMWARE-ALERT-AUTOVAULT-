"""Simulated session-based file-activity dataset generator with strict anti-leakage splits.

Dataset Documentation:
- Nature: 100% SIMULATED (synthetic telemetry generated deterministically with seed=42).
- Granularity: 120 independent file-activity sessions x 20 causal 1-second steps = 2,400 rows.
- Session Balance: 60 benign sessions (normal editing, legitimate zip/media compression,
  high-I/O IDE copy/build bursts) + 60 ransomware-style attack sessions (fast high-entropy,
  throttled stealth encryption, and rename/churn-heavy XOR encryption).
- Anti-Leakage Split: Split strictly by disjoint `session_id` (60% train = 72 sessions,
  20% validation = 24 sessions, 20% held-out test = 24 sessions). Features at step t are
  computed solely from causal observations at step <= t (never from future windows).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

FEATURE_NAMES = ["entropy", "io_velocity", "extension_churn"]


@dataclass(frozen=True)
class SessionDataset:
    X: np.ndarray
    y: np.ndarray
    session_ids: np.ndarray
    profiles: np.ndarray


def generate_simulated_sessions(
    n_benign_sessions: int = 60,
    n_attack_sessions: int = 60,
    steps_per_session: int = 20,
    seed: int = 42,
) -> SessionDataset:
    """Generate a reproducible simulated dataset of benign and ransomware sessions."""
    rng = np.random.default_rng(seed)
    rows: List[List[float]] = []
    labels: List[int] = []
    sess_ids: List[str] = []
    profiles: List[str] = []

    benign_archetypes = ["normal_edit", "legit_archive_zip", "ide_build_burst"]
    attack_archetypes = ["fast_encryptor", "stealth_encryptor", "xor_churn_encryptor"]

    for i in range(n_benign_sessions):
        sid = f"benign_{i:03d}"
        arch = benign_archetypes[i % len(benign_archetypes)]
        for t in range(steps_per_session):
            if arch == "normal_edit":
                ent = float(np.clip(rng.normal(3.9, 0.55), 2.0, 5.8))
                io = float(np.clip(rng.poisson(4) + rng.uniform(0, 3), 0, 18))
                churn = 0.0
            elif arch == "legit_archive_zip":
                # Hard benign case: legitimate high-entropy archive/media writes; occasional .enc backup rename
                is_write_step = 4 <= t <= 12
                ent = float(np.clip(rng.normal(7.35 if is_write_step else 4.2, 0.35), 2.5, 7.85))
                io = float(np.clip(rng.normal(18 if is_write_step else 4, 6), 1, 36))
                churn = 1.0 if (is_write_step and rng.random() < 0.12) else 0.0
            else:
                # Hard benign case: high I/O burst (build/copy) with normal entropy and rare temp rename
                is_burst = 5 <= t <= 14
                ent = float(np.clip(rng.normal(4.9, 0.7), 2.2, 6.8))
                io = float(np.clip(rng.normal(46 if is_burst else 8, 12), 1, 85))
                churn = 1.0 if (is_burst and rng.random() < 0.08) else 0.0

            rows.append([ent, io, churn])
            labels.append(0)
            sess_ids.append(sid)
            profiles.append(arch)

    for i in range(n_attack_sessions):
        sid = f"attack_{i:03d}"
        arch = attack_archetypes[i % len(attack_archetypes)]
        onset = int(rng.integers(2, 5))  # causal pre-attack warm-up steps have label=0
        cum_churn = 0.0

        for t in range(steps_per_session):
            if t < onset:
                ent = float(np.clip(rng.normal(3.8, 0.5), 2.2, 5.5))
                io = float(np.clip(rng.poisson(3), 0, 14))
                churn = 0.0
                lbl = 0
            elif arch == "fast_encryptor":
                ent = float(np.clip(rng.normal(7.85, 0.14), 7.2, 8.0))
                io = float(np.clip(rng.normal(68, 18), 22, 140))
                cum_churn += float(rng.integers(1, 4))
                churn = float(min(cum_churn, 25.0))
                lbl = 1
            elif arch == "stealth_encryptor":
                # Throttled I/O to evade high-I/O-only thresholds; first encryption writes overwrite in-place before rename
                ent = float(np.clip(rng.normal(7.50, 0.28), 6.6, 7.98))
                io = float(np.clip(rng.normal(14, 5), 4, 30))
                if t > onset and rng.random() < 0.60:
                    cum_churn += 1.0
                churn = float(min(cum_churn, 16.0))
                lbl = 1
            else:
                # Small-file XOR encryptor (like ransim.py on short text): moderate entropy, gradual rename churn
                ent = float(np.clip(rng.normal(5.3, 0.65), 4.1, 7.1))
                io = float(np.clip(rng.normal(24, 7), 8, 45))
                if t > onset or rng.random() < 0.5:
                    cum_churn += float(rng.integers(1, 3))
                churn = float(min(cum_churn, 20.0))
                lbl = 1

            rows.append([ent, io, churn])
            labels.append(lbl)
            sess_ids.append(sid)
            profiles.append(arch)

    return SessionDataset(
        X=np.asarray(rows, dtype=np.float64),
        y=np.asarray(labels, dtype=np.int64),
        session_ids=np.asarray(sess_ids),
        profiles=np.asarray(profiles),
    )


def split_by_session(
    dataset: SessionDataset,
    train_frac: float = 0.60,
    val_frac: float = 0.20,
    seed: int = 42,
) -> Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Split dataset into train/val/test by disjoint session_id (stratified benign vs attack)."""
    rng = np.random.default_rng(seed)
    unique_sessions = sorted(set(dataset.session_ids.tolist()))
    benign_sids = [s for s in unique_sessions if s.startswith("benign_")]
    attack_sids = [s for s in unique_sessions if s.startswith("attack_")]

    rng.shuffle(benign_sids)
    rng.shuffle(attack_sids)

    def _slice_group(sids: List[str]) -> Tuple[List[str], List[str], List[str]]:
        n = len(sids)
        n_train = int(round(n * train_frac))
        n_val = int(round(n * val_frac))
        return sids[:n_train], sids[n_train : n_train + n_val], sids[n_train + n_val :]

    b_tr, b_va, b_te = _slice_group(benign_sids)
    a_tr, a_va, a_te = _slice_group(attack_sids)

    split_sessions = {
        "train": set(b_tr + a_tr),
        "val": set(b_va + a_va),
        "test": set(b_te + a_te),
    }

    assert split_sessions["train"].isdisjoint(split_sessions["val"])
    assert split_sessions["train"].isdisjoint(split_sessions["test"])
    assert split_sessions["val"].isdisjoint(split_sessions["test"])

    splits: Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    for split_name, sid_set in split_sessions.items():
        mask = np.isin(dataset.session_ids, list(sid_set))
        splits[split_name] = (
            dataset.X[mask],
            dataset.y[mask],
            dataset.session_ids[mask],
        )
    return splits
