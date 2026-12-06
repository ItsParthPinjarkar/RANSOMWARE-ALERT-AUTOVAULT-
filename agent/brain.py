"""AutoVault ThreatBrain — Versioned ML inference with graceful malformed-input handling."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np

logger = logging.getLogger("autovault.brain")

try:
    import joblib
    from sklearn.ensemble import IsolationForest
except (ImportError, OSError):
    joblib = None
    IsolationForest = None

DEFAULT_ARTIFACT_PATH = Path(__file__).resolve().parent.parent / "ml" / "artifacts" / "threat_models_v1.joblib"


def _sanitize_feature(value: Any, default: float, low: float, high: Optional[float] = None) -> Tuple[float, bool]:
    """Convert raw feature to finite bounded float; flag whether sanitization was needed."""
    if value is None or isinstance(value, bool):
        return default, True
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default, True
    if not math.isfinite(num):
        return default, True
    sanitized = False
    if num < low:
        num = low
        sanitized = True
    if high is not None and num > high:
        num = high
        sanitized = True
    return num, sanitized


class ThreatBrain:
    """Hybrid ML + rule-validated threat detector loading persisted versioned artifacts."""

    def __init__(self, artifact_path: Optional[Path] = None):
        self.artifact_path = Path(artifact_path) if artifact_path else DEFAULT_ARTIFACT_PATH
        self.model_version = "fallback-inline-v1"
        self.scaler = None
        self.iso_forest = None
        self.iso_threshold = 0.05
        self.xgb_model = None
        self.xgb_threshold = 0.5
        self.loaded_from_artifact = False

        if joblib is not None and self.artifact_path.is_file():
            try:
                bundle = joblib.load(self.artifact_path)
                self.model_version = str(bundle.get("version", "1.0.0"))
                self.scaler = bundle.get("scaler")
                self.iso_forest = bundle.get("isolation_forest")
                self.iso_threshold = float(bundle.get("iso_anomaly_threshold", 0.05))
                self.xgb_model = bundle.get("xgboost")
                if self.xgb_model is not None and hasattr(self.xgb_model, "set_params"):
                    self.xgb_model.set_params(n_jobs=1)
                self.xgb_threshold = float(bundle.get("xgb_prob_threshold", 0.5))
                self.loaded_from_artifact = self.scaler is not None and (
                    self.xgb_model is not None or self.iso_forest is not None
                )
            except Exception as exc:
                logger.warning("Failed to load model artifact %s: %s", self.artifact_path, exc)

        if not self.loaded_from_artifact and IsolationForest is not None:
            np.random.seed(42)
            entropy = np.random.normal(3.8, 0.6, 200).clip(2.0, 5.5)
            io_velocity = np.random.uniform(0, 15, 200)
            churn = np.random.uniform(0, 0.2, 200)
            self.X_train = np.column_stack((entropy, io_velocity, churn))
            self.iso_forest = IsolationForest(
                contamination=0.02,
                n_estimators=100,
                random_state=42,
            )
            self.iso_forest.fit(self.X_train)

    def analyze(self, entropy: Any, io_velocity: Any, extension_churn: Any) -> Dict[str, Any]:
        ent, s1 = _sanitize_feature(entropy, default=3.5, low=0.0, high=8.0)
        io_v, s2 = _sanitize_feature(io_velocity, default=0.0, low=0.0, high=100_000.0)
        churn, s3 = _sanitize_feature(extension_churn, default=0.0, low=0.0, high=10_000.0)
        input_sanitized = s1 or s2 or s3

        xgb_prob: Optional[float] = None
        iso_score: Optional[float] = None

        if self.loaded_from_artifact and self.scaler is not None:
            X_raw = np.array([[ent, io_v, churn]], dtype=np.float64)
            X_sc = self.scaler.transform(X_raw)
            if self.iso_forest is not None:
                # Positive decision_function = normal; negate so higher = more anomalous
                raw_df = float(self.iso_forest.decision_function(X_sc)[0])
                iso_score = -raw_df
            if self.xgb_model is not None:
                xgb_prob = float(self.xgb_model.predict_proba(X_sc)[0, 1])

            if xgb_prob is not None:
                is_threat = bool(xgb_prob >= self.xgb_threshold)
                anomaly_score = round(0.5 - xgb_prob, 4)  # negative when threat
                confidence = round(xgb_prob * 100.0, 2)
            else:
                is_threat = bool((iso_score or 0.0) >= self.iso_threshold)
                anomaly_score = round(-(iso_score or 0.0), 4)
                confidence = round(min(100.0, abs(anomaly_score) * 100.0), 2)
        elif self.iso_forest is not None:
            X_test = np.array([[ent, io_v, churn]], dtype=np.float64)
            prediction = self.iso_forest.predict(X_test)[0]
            score = float(self.iso_forest.decision_function(X_test)[0])
            has_attack_signal = ent >= 7.0 or io_v >= 35 or churn >= 2
            is_threat = bool((prediction == -1 and has_attack_signal) or churn >= 3 or ent >= 7.8)
            anomaly_score = round(-abs(score) if is_threat else max(score, 0.05), 4)
            confidence = round(abs(anomaly_score) * 100.0, 2)
        else:
            # Rule/statistical fallback when ML binaries are unavailable
            z_ent = max(0.0, (ent - 5.5) / 2.3)
            z_io = max(0.0, (io_v - 15.0) / 35.0)
            z_churn = max(0.0, churn / 3.0)
            risk = max(z_ent, z_io, z_churn)
            is_threat = bool(ent >= 7.8 or churn >= 3 or (ent >= 7.0 and io_v >= 50) or risk >= 1.2)
            anomaly_score = round(0.15 - (0.45 * risk), 4)
            confidence = round(min(100.0, abs(anomaly_score) * 100.0), 2)

        if not is_threat:
            if (xgb_prob is not None and xgb_prob >= 0.30) or ent >= 7.2 or io_v >= 45:
                threat_level = "ELEVATED"
            else:
                threat_level = "NORMAL"
        elif (xgb_prob is not None and xgb_prob >= 0.85) or churn >= 5 or ent >= 7.8:
            threat_level = "CRITICAL"
        else:
            threat_level = "HIGH"

        if is_threat:
            recommendation = "INITIATE_LOCKDOWN"
        elif threat_level == "ELEVATED":
            recommendation = "INCREASE_MONITORING"
        else:
            recommendation = "CONTINUE_MONITORING"

        return {
            "is_threat": is_threat,
            "anomaly_score": float(anomaly_score),
            "confidence": float(confidence),
            "threat_level": threat_level,
            "recommendation": recommendation,
            "xgb_probability": round(xgb_prob, 4) if xgb_prob is not None else None,
            "iso_anomaly_score": round(iso_score, 4) if iso_score is not None else None,
            "input_sanitized": input_sanitized,
            "model_version": self.model_version,
        }

    def get_status(self) -> Dict[str, Any]:
        return {
            "status": "active",
            "model": "XGBoost+IsolationForest" if self.loaded_from_artifact else (
                "IsolationForest-Inline" if self.iso_forest is not None else "Rule-Fallback"
            ),
            "model_version": self.model_version,
            "loaded_from_artifact": self.loaded_from_artifact,
            "xgb_threshold": self.xgb_threshold,
            "iso_threshold": self.iso_threshold,
        }
