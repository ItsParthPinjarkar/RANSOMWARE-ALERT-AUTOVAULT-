import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "agent"))

from brain import ThreatBrain  # noqa: E402
from ml.dataset import generate_simulated_sessions, split_by_session  # noqa: E402
from ml.evaluate import compute_classification_metrics, rule_based_predict  # noqa: E402
from ml.train import train_and_evaluate  # noqa: E402


def test_session_split_has_zero_leakage():
    dataset = generate_simulated_sessions(seed=42)
    splits = split_by_session(dataset, train_frac=0.60, val_frac=0.20, seed=42)

    s_train = set(splits["train"][2].tolist())
    s_val = set(splits["val"][2].tolist())
    s_test = set(splits["test"][2].tolist())

    assert len(s_train) == 72
    assert len(s_val) == 24
    assert len(s_test) == 24
    assert s_train.isdisjoint(s_val)
    assert s_train.isdisjoint(s_test)
    assert s_val.isdisjoint(s_test)


def test_rule_baseline_and_ml_evaluation_report():
    report = train_and_evaluate(save_artifacts=False)
    metrics = report["held_out_test_metrics"]

    for name in ("rule_baseline", "isolation_forest", "xgboost"):
        m = metrics[name]
        for key in ("precision", "recall", "f1", "roc_auc", "fpr", "fnr", "confusion_matrix"):
            assert key in m
        assert 0.0 <= m["f1"] <= 1.0
        assert 0.0 <= m["roc_auc"] <= 1.0

    # Supervised XGBoost beats simple rule baseline on held-out F1
    assert metrics["xgboost"]["f1"] > metrics["rule_baseline"]["f1"]


def test_threat_brain_inference_and_malformed_features(tmp_path):
    brain = ThreatBrain()
    status = brain.get_status()
    assert status["status"] == "active"
    assert status["loaded_from_artifact"] is True

    benign = brain.analyze(3.7, 4, 0)
    assert benign["is_threat"] is False
    assert benign["threat_level"] == "NORMAL"
    assert benign["input_sanitized"] is False

    attack = brain.analyze(7.92, 75, 6)
    assert attack["is_threat"] is True
    assert attack["threat_level"] in ("HIGH", "CRITICAL")
    assert attack["recommendation"] == "INITIATE_LOCKDOWN"

    # Malformed / missing / NaN / Inf / out-of-range inputs must not raise
    for args in [
        (float("nan"), None, "not-a-number"),
        (float("inf"), -100, -5),
        (99.0, True, False),
    ]:
        res = brain.analyze(*args)
        assert res["input_sanitized"] is True
        assert res["threat_level"] in ("NORMAL", "ELEVATED", "HIGH", "CRITICAL")

    # Missing model artifact falls back gracefully
    fallback_brain = ThreatBrain(artifact_path=tmp_path / "does_not_exist.joblib")
    assert fallback_brain.loaded_from_artifact is False
    fb_attack = fallback_brain.analyze(7.95, 80, 6)
    assert fb_attack["is_threat"] is True


def test_e2e_demo_and_benchmark_scripts():
    from scripts.benchmark import run_benchmark
    from scripts.run_demo_e2e import run_e2e_demo

    demo_report = run_e2e_demo()
    assert demo_report["status"] == "PASS"
    assert demo_report["benign_check"]["prediction"]["is_threat"] is False
    assert demo_report["attack_check"]["prediction"]["is_threat"] is True
    assert demo_report["containment"]["simulated_enforcer"]["simulated"] is True

    bench_report = run_benchmark(iterations=15)
    assert bench_report["inference_latency_ms"]["iterations"] == 15
    assert bench_report["inference_latency_ms"]["p95"] >= 0.0
