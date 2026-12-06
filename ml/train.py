"""Train, validate, evaluate, and persist versioned AutoVault detection models.

Usage:
  python -m ml.train
"""

from __future__ import annotations

import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import sklearn
import xgboost as xgb
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from ml.dataset import FEATURE_NAMES, generate_simulated_sessions, split_by_session
from ml.evaluate import compute_classification_metrics, rule_based_predict

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_FILENAME = "threat_models_v1.joblib"
METADATA_FILENAME = "metadata_v1.json"
METRICS_REPORT_PATH = Path(__file__).resolve().parent / "metrics_report.json"


def _tune_binary_threshold(y_val: np.ndarray, scores: np.ndarray, candidates: np.ndarray) -> float:
    best_thr = float(candidates[0])
    best_f1 = -1.0
    for thr in candidates:
        preds = (scores >= thr).astype(np.int64)
        tp = int(np.sum((preds == 1) & (y_val == 1)))
        fp = int(np.sum((preds == 1) & (y_val == 0)))
        fn = int(np.sum((preds == 0) & (y_val == 1)))
        denom = 2 * tp + fp + fn
        f1 = (2 * tp / denom) if denom > 0 else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_thr = float(thr)
    return best_thr


def train_and_evaluate(save_artifacts: bool = True) -> Dict[str, Any]:
    """Train IsolationForest + XGBoost using session-based train/val/test split."""
    dataset = generate_simulated_sessions(seed=42)
    splits = split_by_session(dataset, train_frac=0.60, val_frac=0.20, seed=42)

    X_train, y_train, s_train = splits["train"]
    X_val, y_val, s_val = splits["val"]
    X_test, y_test, s_test = splits["test"]

    # Standardize features strictly using training split statistics
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_val_sc = scaler.transform(X_val)
    X_test_sc = scaler.transform(X_test)

    # 1. Rule-Based Baseline
    rule_test_preds, rule_test_scores = rule_based_predict(X_test)
    rule_metrics = compute_classification_metrics(y_test, rule_test_preds, rule_test_scores)

    # 2. Unsupervised IsolationForest (trained strictly on BENIGN training rows)
    X_train_benign = X_train_sc[y_train == 0]
    iso_forest = IsolationForest(
        n_estimators=150,
        contamination=0.05,
        random_state=42,
    )
    iso_forest.fit(X_train_benign)

    # Higher anomaly_score_val = more anomalous (-decision_function)
    iso_val_scores = -iso_forest.decision_function(X_val_sc)
    iso_thr = _tune_binary_threshold(
        y_val,
        iso_val_scores,
        np.linspace(-0.15, 0.25, 41),
    )
    iso_test_scores = -iso_forest.decision_function(X_test_sc)
    iso_test_preds = (iso_test_scores >= iso_thr).astype(np.int64)
    iso_metrics = compute_classification_metrics(y_test, iso_test_preds, iso_test_scores)
    iso_metrics["validation_tuned_anomaly_threshold"] = round(iso_thr, 4)

    # 3. Supervised XGBoost Classifier (n_jobs=1 avoids threadpool overhead on 1-row live inference)
    xgb_clf = xgb.XGBClassifier(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=1.0,
        eval_metric="logloss",
        n_jobs=1,
        random_state=42,
    )
    xgb_clf.fit(X_train_sc, y_train)

    xgb_val_probs = xgb_clf.predict_proba(X_val_sc)[:, 1]
    xgb_thr = _tune_binary_threshold(
        y_val,
        xgb_val_probs,
        np.linspace(0.20, 0.85, 27),
    )
    xgb_test_probs = xgb_clf.predict_proba(X_test_sc)[:, 1]
    xgb_test_preds = (xgb_test_probs >= xgb_thr).astype(np.int64)
    xgb_metrics = compute_classification_metrics(y_test, xgb_test_preds, xgb_test_probs)
    xgb_metrics["validation_tuned_prob_threshold"] = round(xgb_thr, 4)

    report: Dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "source": "Simulated via ml/dataset.py (generate_simulated_sessions, seed=42)",
            "is_simulated": True,
            "total_sessions": int(len(set(dataset.session_ids.tolist()))),
            "total_rows": int(len(dataset.y)),
            "features": FEATURE_NAMES,
            "split_policy": "Disjoint session_id (60% train / 20% val / 20% test), causal step<=t features only",
            "splits": {
                "train": {
                    "sessions": int(len(set(s_train.tolist()))),
                    "rows": int(len(y_train)),
                    "attack_ratio": round(float(np.mean(y_train)), 4),
                },
                "val": {
                    "sessions": int(len(set(s_val.tolist()))),
                    "rows": int(len(y_val)),
                    "attack_ratio": round(float(np.mean(y_val)), 4),
                },
                "test": {
                    "sessions": int(len(set(s_test.tolist()))),
                    "rows": int(len(y_test)),
                    "attack_ratio": round(float(np.mean(y_test)), 4),
                },
            },
        },
        "library_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
            "xgboost": xgb.__version__,
            "joblib": joblib.__version__,
        },
        "held_out_test_metrics": {
            "rule_baseline": rule_metrics,
            "isolation_forest": iso_metrics,
            "xgboost": xgb_metrics,
        },
        "comparison_vs_baseline": {
            "isolation_forest_beats_rule_f1": iso_metrics["f1"] > rule_metrics["f1"],
            "xgboost_beats_rule_f1": xgb_metrics["f1"] > rule_metrics["f1"],
        },
    }

    if save_artifacts:
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        model_path = ARTIFACTS_DIR / MODEL_FILENAME
        bundle = {
            "version": "1.0.0",
            "feature_names": FEATURE_NAMES,
            "scaler": scaler,
            "isolation_forest": iso_forest,
            "iso_anomaly_threshold": iso_thr,
            "xgboost": xgb_clf,
            "xgb_prob_threshold": xgb_thr,
            "library_versions": report["library_versions"],
        }
        joblib.dump(bundle, model_path)
        sha256 = hashlib.sha256(model_path.read_bytes()).hexdigest()

        meta = {
            "model_version": "1.0.0",
            "artifact_file": MODEL_FILENAME,
            "sha256": sha256,
            "feature_names": FEATURE_NAMES,
            "library_versions": report["library_versions"],
            "iso_anomaly_threshold": iso_thr,
            "xgb_prob_threshold": xgb_thr,
            "held_out_test_metrics": report["held_out_test_metrics"],
        }
        (ARTIFACTS_DIR / METADATA_FILENAME).write_text(json.dumps(meta, indent=2), encoding="utf-8")
        METRICS_REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["artifact_sha256"] = sha256

    return report


def main() -> int:
    report = train_and_evaluate(save_artifacts=True)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
