import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "agent"))

from security_utils import mask_sensitive, resolve_safe_path  # noqa: E402


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT_DIR / rel_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mcp_server = _load_module("mcp_server_mod", "mcp-server/server.py")
mcp_forensics = _load_module("mcp_forensics_mod", "mcp-server/forensics.py")
mcp_threat = _load_module("mcp_threat_mod", "mcp-server/threat_intel.py")
mcp_net = _load_module("mcp_net_mod", "mcp-server/network_monitor.py")


def test_resolve_safe_path_blocks_traversal(tmp_path):
    inside = tmp_path / "vault" / "doc.txt"
    inside.parent.mkdir(parents=True)
    inside.write_text("ok", encoding="utf-8")

    resolved = resolve_safe_path("vault/doc.txt", allowed_base=tmp_path)
    assert resolved == inside.resolve()

    for evil in ["../../etc/passwd", "..\\..\\Windows\\System32", "vault/\x00bad.txt", "   "]:
        with pytest.raises(ValueError):
            resolve_safe_path(evil, allowed_base=tmp_path)


def test_mcp_tools_reject_path_traversal():
    for coro in [
        mcp_server.tool_scan_directory("../../etc"),
        mcp_server.tool_analyze_file("../../etc/passwd"),
        mcp_server.tool_create_snapshot("../../etc"),
        mcp_forensics.tool_analyze_file_deep("../../etc/passwd"),
        mcp_forensics.tool_build_timeline("../../etc"),
        mcp_forensics.tool_detect_ransomware("../../etc"),
        mcp_forensics.tool_generate_forensic_report("../../etc"),
        mcp_threat.tool_analyze_file_iocs("../../etc/passwd"),
        mcp_threat.tool_analyze_directory_threats("../../etc"),
        mcp_threat.tool_generate_threat_report("../../etc"),
    ]:
        out = json.loads(asyncio.run(coro))
        if isinstance(out, list):
            assert "error" in out[0]
        else:
            assert "error" in out


def test_mcp_compare_snapshots_malformed_and_oversized():
    bad = json.loads(asyncio.run(mcp_forensics.tool_compare_snapshots("{bad", "{}")))
    assert "error" in bad

    big = json.loads(asyncio.run(mcp_forensics.tool_compare_snapshots("x" * 1_000_005, "{}")))
    assert "error" in big


def test_mcp_network_ipv6_port_parsing():
    assert mcp_net._extract_port("[::1]:8080") == 8080
    assert mcp_net._extract_port("127.0.0.1:4444") == 4444
    assert mcp_net._extract_port("invalid") is None


def test_mask_sensitive_redacts_tokens():
    sample = "token=ghp_1234567890abcdef123456 key=sk-proj-abcdefghijklmnopqrstuvwxyz priv=0x" + ("a" * 64)
    masked = mask_sensitive(sample)
    assert "ghp_1234567890" not in masked
    assert "sk-proj-abcdef" not in masked
    assert "a" * 64 not in masked
    assert "[REDACTED]" in masked
