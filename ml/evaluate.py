"""Evaluation utilities and CLI comparing Rule Baseline, Isolation Forest, and XGBoost."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def rule_based_predict(X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Simple interpretable rule baseline using entropy + extension churn + I/O burst."""
    entropy = X[:, 0]
    io_vel = X[:, 1]
    churn = X[:, 2]

    preds = (
        (entropy >= 7.8)
        | (churn >= 3.0)
        | ((entropy >= 7.0) & (io_vel >= 50.0))
    ).astype(np.int64)

    # Continuous heuristic risk score for ROC-AUC computation
    scores = np.maximum.reduce([
        np.clip((entropy - 5.0) / 3.0, 0.0, 1.0),
        np.clip(churn / 4.0, 0.0, 1.0),
        np.clip(io_vel / 80.0, 0.0, 1.0) * 0.7,
    ])
    return preds, scores


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_score: np.ndarray,
) -> Dict[str, Any]:
    """Compute precision, recall, F1, ROC-AUC, confusion matrix, FPR, and FNR."""
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    fnr = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0
    roc_auc = float(roc_auc_score(y_true, y_score)) if len(np.unique(y_true)) > 1 else 0.0

    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(roc_auc, 4),
        "fpr": round(fpr, 4),
        "fnr": round(fnr, 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        "support": {"benign": int(tn + fp), "attack": int(fn + tp)},
    }


def main() -> int:
    from ml.train import train_and_evaluate

    report = train_and_evaluate(save_artifacts=False)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
