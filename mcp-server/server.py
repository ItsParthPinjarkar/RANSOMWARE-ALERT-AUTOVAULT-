"""AutoVault MCP Server — Exposes security monitoring tools for TrueForge agent.

MCP SDK v2 compatible — uses MCPServer and @app.tool() decorator.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Any, Dict, Optional

# Ensure agent/ modules are importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "agent"))

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    class MCPServer:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name

        def tool(self, **_kwargs: Any):
            return lambda fn: fn

        async def run_stdio_async(self) -> None:
            raise RuntimeError("The 'mcp' package is not installed. Run: pip install -r mcp-server/requirements.txt")

from brain import ThreatBrain
import ransim
from security_utils import calculate_file_entropy_safe, resolve_safe_path
from watchdog_monitor import FileWatcher

logger = logging.getLogger("autovault.mcp.core")
app = MCPServer("autovault-security-agent")

watcher: Optional[FileWatcher] = None
brain: Optional[ThreatBrain] = None
vault_state: Dict[str, Any] = {
    "latest_cid": None,
    "latest_tx": None,
    "snapshots": [],
    "lockdowns": [],
    "network_blocked": False,
}


def calculate_file_entropy(filepath: str) -> float:
    """Calculate bounded Shannon entropy of a file."""
    return calculate_file_entropy_safe(filepath)


def _scan_directory(directory: str, allowed_base: Optional[str] = None) -> Dict[str, Any]:
    """Scan a validated directory for ransomware indicators."""
    safe_dir = resolve_safe_path(directory, allowed_base=allowed_base)
    results: Dict[str, Any] = {
        "total_files": 0,
        "high_entropy_files": [],
        "recently_modified": [],
        "suspicious_extensions": [],
        "directory": str(safe_dir),
    }

    suspicious_exts = {".locked", ".encrypted", ".enc", ".crypto", ".crypted"}
    now = time.time()

    with os.scandir(safe_dir) as entries:
        for entry in entries:
            if not entry.is_file():
                continue
            results["total_files"] += 1
            stat = entry.stat()

            entropy = calculate_file_entropy(entry.path)
            if entropy > 7.5:
                results["high_entropy_files"].append({
                    "name": entry.name,
                    "entropy": round(entropy, 2),
                    "size": stat.st_size,
                })

            if now - stat.st_mtime < 60:
                results["recently_modified"].append({
                    "name": entry.name,
                    "modified_ago": round(now - stat.st_mtime, 1),
                    "size": stat.st_size,
                })

            _, ext = os.path.splitext(entry.name)
            if ext.lower() in suspicious_exts:
                results["suspicious_extensions"].append(entry.name)

    return results


def get_recommendation(analysis: Dict[str, Any]) -> str:
    """Return human-readable response recommendation based on threat level."""
    level = analysis.get("threat_level")
    if level == "CRITICAL":
        return "IMMEDIATE ACTION REQUIRED: Initiate lockdown, suspend process, and block network."
    if level == "HIGH":
        return "Investigate immediately. High anomaly score suggests potential ransomware activity."
    if level == "ELEVATED":
        return "Monitor closely. Some unusual activity detected; continue watching."
    return "System appears normal. No action required."


@app.tool(
    name="scan_directory",
    description="Scan a directory for ransomware indicators: high-entropy files, suspicious extensions, recent modifications",
)
async def tool_scan_directory(directory: str) -> str:
    try:
        return json.dumps(_scan_directory(directory), indent=2)
    except (ValueError, OSError) as exc:
        return json.dumps({"error": str(exc)}, indent=2)


@app.tool(
    name="analyze_threat",
    description="Analyze file system telemetry to detect ransomware activity using ML model",
)
async def tool_analyze_threat(entropy: float, io_velocity: int, extension_churn: int) -> str:
    global brain
    if brain is None:
        brain = ThreatBrain()

    analysis = brain.analyze(entropy, io_velocity, extension_churn)
    analysis["recommendation"] = get_recommendation(analysis)
    analysis["timestamp"] = datetime.now().isoformat()
    return json.dumps(analysis, indent=2)


@app.tool(
    name="get_vault_status",
    description="Get current blockchain vault status including latest CID, transaction hash, and lockdown history",
)
async def tool_get_vault_status() -> str:
    return json.dumps(vault_state, indent=2)


@app.tool(
    name="create_snapshot",
    description="Create a snapshot digest of the monitored directory",
)
async def tool_create_snapshot(directory: str) -> str:
    try:
        safe_dir = resolve_safe_path(directory)
        h = hashlib.sha256()
        with os.scandir(safe_dir) as entries:
            for entry in sorted(entries, key=lambda e: e.name):
                if entry.is_file():
                    with open(entry.path, "rb") as fh:
                        while chunk := fh.read(65536):
                            h.update(chunk)
    except (ValueError, OSError) as exc:
        return json.dumps({"error": str(exc)}, indent=2)

    cid = f"QmAutoVault{h.hexdigest()[:20]}"
    vault_state["latest_cid"] = cid
    vault_state["snapshots"].append({
        "cid": cid,
        "directory": str(safe_dir),
        "timestamp": datetime.now().isoformat(),
    })

    return json.dumps({
        "success": True,
        "cid": cid,
        "snapshots_count": len(vault_state["snapshots"]),
    }, indent=2)


@app.tool(
    name="analyze_file",
    description="Analyze a specific file for ransomware indicators (entropy, content patterns)",
)
async def tool_analyze_file(filepath: str) -> str:
    try:
        safe_file = resolve_safe_path(filepath)
    except ValueError as exc:
        return json.dumps({"error": str(exc)}, indent=2)

    if not safe_file.is_file():
        return json.dumps({"error": f"File not found: {safe_file}"}, indent=2)

    entropy = calculate_file_entropy(str(safe_file))
    stat = safe_file.stat()

    analysis = {
        "filepath": str(safe_file),
        "size": stat.st_size,
        "entropy": round(entropy, 2),
        "entropy_level": "HIGH" if entropy > 7.5 else "NORMAL",
        "last_modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "is_suspicious": entropy > 7.5 or str(safe_file).endswith((".locked", ".encrypted", ".enc")),
        "recommendation": "Investigate immediately" if entropy > 7.5 else "Normal",
    }
    return json.dumps(analysis, indent=2)


@app.tool(
    name="get_system_health",
    description="Get overall system health metrics including monitored processes, disk usage, and threat history",
)
async def tool_get_system_health() -> str:
    health = {
        "timestamp": datetime.now().isoformat(),
        "vault_state": vault_state,
        "watcher_active": watcher is not None and watcher.running,
        "brain_active": brain is not None,
        "total_snapshots": len(vault_state["snapshots"]),
        "total_lockdowns": len(vault_state["lockdowns"]),
        "network_blocked": vault_state["network_blocked"],
    }
    return json.dumps(health, indent=2)


@app.tool(
    name="simulate_normal_activity",
    description="Generate bounded normal file activity for testing/demonstration purposes",
)
async def tool_simulate_normal_activity(directory: str) -> str:
    try:
        safe_dir = resolve_safe_path(directory)
        ransim.setup_test_vault(str(safe_dir))
        ransim.simulate_normal_activity(str(safe_dir), max_ticks=10)
        return json.dumps({"success": True, "message": f"Bounded normal activity started in {safe_dir}"})
    except (ValueError, OSError) as exc:
        return json.dumps({"error": str(exc)}, indent=2)


@app.tool(
    name="investigate_process",
    description="Investigate a suspicious process: check its open files, network connections, and resource usage",
)
async def tool_investigate_process(pid: int) -> str:
    if not isinstance(pid, int) or pid <= 0:
        return json.dumps({"error": "PID must be a positive integer"}, indent=2)
    try:
        import psutil
        proc = psutil.Process(pid)
        info = {
            "pid": pid,
            "name": proc.name(),
            "status": proc.status(),
            "cpu_percent": proc.cpu_percent(),
            "memory_percent": proc.memory_percent(),
            "create_time": datetime.fromtimestamp(proc.create_time()).isoformat(),
            "open_files": [{"path": f.path, "fd": f.fd} for f in proc.open_files()[:10]],
            "connections": [{"fd": c.fd, "family": str(c.family), "type": str(c.type)} for c in proc.net_connections()[:5]],
            "is_suspicious": proc.cpu_percent() > 80 or len(proc.open_files()) > 50,
        }
    except ImportError:
        info = {"error": "psutil not installed"}
    except Exception as exc:
        info = {"error": str(exc)}

    return json.dumps(info, indent=2)


async def main() -> None:
    """Run the MCP server."""
    global watcher, brain
    try:
        safe_vault = resolve_safe_path("./agent/test_vault")
        watcher = FileWatcher(str(safe_vault))
        brain = ThreatBrain()
        watcher.start()
    except Exception as exc:
        logger.warning("Could not initialize watcher/brain: %s", exc)

    logger.info("AutoVault MCP Server starting...")
    await app.run_stdio_async()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
