import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "agent"))

import enforcer  # noqa: E402
import ransim  # noqa: E402
from brain import ThreatBrain  # noqa: E402
from main import AutoVaultAgent  # noqa: E402
from scripts.simulate_activity import run_activity_scenario  # noqa: E402
from security_utils import calculate_file_entropy_safe, calculate_shannon_entropy_bytes  # noqa: E402
from vault import BlockchainVault  # noqa: E402
from watchdog_monitor import FileWatcher  # noqa: E402


def test_shannon_entropy_calculation(tmp_path):
    assert calculate_shannon_entropy_bytes(b"") == 0.0
    assert calculate_shannon_entropy_bytes(b"A" * 100) == 0.0

    plain_file = tmp_path / "plain.txt"
    plain_file.write_text("Standard enterprise policy documentation text.\n" * 10, encoding="utf-8")
    ent_plain = calculate_file_entropy_safe(plain_file)
    assert 3.0 <= ent_plain <= 5.5

    rand_file = tmp_path / "random.bin"
    rand_file.write_bytes(os.urandom(4096))
    ent_rand = calculate_file_entropy_safe(rand_file)
    assert ent_rand > 7.5

    assert calculate_file_entropy_safe(tmp_path / "missing.bin") == 0.0


def test_file_watcher_detects_simulated_attack(tmp_path):
    summary = run_activity_scenario(tmp_path, mode="benign", seed=42)
    assert summary["benign_files"] == 8

    watcher = FileWatcher(str(tmp_path))
    brain = ThreatBrain()
    watcher.start()
    try:
        time.sleep(0.35)
        tel_benign = watcher.get_telemetry()
        assert tel_benign["files_scanned"] == 8
        assert brain.analyze(tel_benign["entropy"], tel_benign["io_velocity"], tel_benign["extension_churn"])["is_threat"] is False

        run_activity_scenario(tmp_path, mode="attack", seed=42)
        time.sleep(0.45)
        tel_attack = watcher.get_telemetry()
        assert tel_attack["extension_churn"] >= 5
        assert tel_attack["entropy"] > 7.4
        res = brain.analyze(tel_attack["entropy"], tel_attack["io_velocity"], tel_attack["extension_churn"])
        assert res["is_threat"] is True
    finally:
        watcher.stop()


def test_enforcer_and_vault_safety(tmp_path):
    # Enforcer must never suspend the monitoring process itself
    assert enforcer.suspend_process(os.getpid()) is False
    assert enforcer.suspend_process(-1) is False

    res = enforcer.execute_lockdown(os.getpid(), "QmTest123")
    assert res["simulated"] is True
    assert res["suspended"] is True

    ransim.setup_test_vault(str(tmp_path))
    vault = BlockchainVault()
    cid = vault.take_snapshot(str(tmp_path))
    assert cid.startswith("QmDemo")
    tx = vault.trigger_lockdown_contract(cid)
    assert tx.startswith("0x") and len(tx) == 66


class _FakeWebSocket:
    def __init__(self, messages):
        self._messages = list(messages)
        self.sent = []
        self.request = None

    async def send(self, msg):
        self.sent.append(json.loads(msg))

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._messages:
            raise StopAsyncIteration
        return self._messages.pop(0)


def test_agent_websocket_validation(tmp_path):
    rel_folder = "agent/test_vault_unit"
    test_dir = ROOT_DIR / rel_folder
    ransim.setup_test_vault(str(test_dir))
    try:
        agent = AutoVaultAgent(watch_folder=str(test_dir))
        ws = _FakeWebSocket([
            "not-json",
            json.dumps({"action": "unknown_cmd"}),
            json.dumps({"action": "manual_snapshot"}),
            json.dumps({"action": "reset"}),
            "x" * 5000,
        ])
        asyncio.run(agent.handle_client(ws))

        types = [m.get("type") for m in ws.sent]
        assert "telemetry" in types
        assert "vault" in types
        assert types.count("error") >= 3
    finally:
        import shutil
        shutil.rmtree(test_dir, ignore_errors=True)
