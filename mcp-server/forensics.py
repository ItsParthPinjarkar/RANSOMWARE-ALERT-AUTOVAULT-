"""AutoVault Forensics MCP Server — Deep forensic analysis tools."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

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
            raise RuntimeError("The 'mcp' package is not installed.")

from security_utils import (
    MAX_DEFAULT_READ_BYTES,
    calculate_file_entropy_safe,
    calculate_shannon_entropy_bytes,
    resolve_safe_path,
)

logger = logging.getLogger("autovault.mcp.forensics")
app = MCPServer("autovault-forensics")


def calculate_file_entropy(filepath: str) -> float:
    """Calculate bounded Shannon entropy of a file."""
    return calculate_file_entropy_safe(filepath)


def calculate_entropy_map(
    filepath: str,
    chunk_size: int = 1024,
    allowed_base: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Calculate bounded per-chunk entropy map of a validated file."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    safe_path = resolve_safe_path(filepath, allowed_base=allowed_base)
    try:
        with open(safe_path, "rb") as fh:
            data = fh.read(MAX_DEFAULT_READ_BYTES)
        if not data:
            return []

        entropy_map: List[Dict[str, Any]] = []
        for i in range(0, len(data), chunk_size):
            chunk = data[i : i + chunk_size]
            if not chunk:
                continue
            entropy = calculate_shannon_entropy_bytes(chunk)
            entropy_map.append({
                "offset": i,
                "size": len(chunk),
                "entropy": round(entropy, 4),
                "is_encrypted": entropy > 7.5,
            })
        return entropy_map
    except OSError as exc:
        logger.warning("Failed entropy map for %s: %s", safe_path, exc)
        return []


def format_size(size_bytes: int | float) -> str:
    """Format byte size into human-readable string."""
    val = float(size_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if val < 1024.0:
            return f"{val:.2f} {unit}"
        val /= 1024.0
    return f"{val:.2f} TB"


def extract_file_metadata(filepath: str, allowed_base: Optional[str] = None) -> Dict[str, Any]:
    """Extract metadata and hashes for a validated file."""
    try:
        safe_path = resolve_safe_path(filepath, allowed_base=allowed_base)
        stat = safe_path.stat()

        md5_hash = hashlib.md5(usedforsecurity=False)
        sha1_hash = hashlib.sha1(usedforsecurity=False)
        sha256_hash = hashlib.sha256()

        read_total = 0
        with open(safe_path, "rb") as fh:
            while read_total < MAX_DEFAULT_READ_BYTES:
                chunk = fh.read(min(8192, MAX_DEFAULT_READ_BYTES - read_total))
                if not chunk:
                    break
                read_total += len(chunk)
                md5_hash.update(chunk)
                sha1_hash.update(chunk)
                sha256_hash.update(chunk)

        entropy = calculate_file_entropy(str(safe_path))
        return {
            "path": str(safe_path),
            "name": safe_path.name,
            "extension": safe_path.suffix,
            "size": stat.st_size,
            "size_human": format_size(stat.st_size),
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "accessed": datetime.fromtimestamp(stat.st_atime).isoformat(),
            "permissions": oct(stat.st_mode)[-3:],
            "md5": md5_hash.hexdigest(),
            "sha1": sha1_hash.hexdigest(),
            "sha256": sha256_hash.hexdigest(),
            "entropy": round(entropy, 4),
            "is_suspicious": entropy > 7.5,
        }
    except (ValueError, OSError) as exc:
        return {"error": str(exc)}


def build_timeline(directory: str, allowed_base: Optional[str] = None) -> List[Dict[str, Any]]:
    """Build file modification timeline for a validated directory."""
    timeline: List[Dict[str, Any]] = []
    try:
        safe_dir = resolve_safe_path(directory, allowed_base=allowed_base)
        with os.scandir(safe_dir) as entries:
            for entry in entries:
                if entry.is_file():
                    stat = entry.stat()
                    timeline.append({
                        "filename": entry.name,
                        "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        "accessed": datetime.fromtimestamp(stat.st_atime).isoformat(),
                        "size": stat.st_size,
                        "entropy": round(calculate_file_entropy(entry.path), 4),
                    })
        timeline.sort(key=lambda x: x["modified"])
    except (ValueError, OSError) as exc:
        timeline.append({"error": str(exc)})
    return timeline


def detect_ransomware_indicators(directory: str, allowed_base: Optional[str] = None) -> Dict[str, Any]:
    """Detect ransomware indicators inside a validated directory."""
    indicators: Dict[str, Any] = {
        "encrypted_files": [],
        "suspicious_extensions": [],
        "high_entropy_files": [],
        "recent_mass_modifications": [],
        "ransom_notes": [],
        "risk_score": 0,
        "risk_level": "LOW",
    }

    suspicious_exts = {".locked", ".encrypted", ".enc", ".crypto", ".crypted", ".vault", ".cry"}
    ransom_keywords = ["readme", "decrypt", "recover", "restore", "help", "how_to"]
    now = time.time()
    recent_mods = []

    try:
        safe_dir = resolve_safe_path(directory, allowed_base=allowed_base)
        with os.scandir(safe_dir) as entries:
            for entry in entries:
                if not entry.is_file():
                    continue
                stat = entry.stat()
                _, ext = os.path.splitext(entry.name)
                name_lower = entry.name.lower()

                if ext.lower() in suspicious_exts:
                    indicators["suspicious_extensions"].append(entry.name)
                    indicators["risk_score"] += 30

                entropy = calculate_file_entropy(entry.path)
                if entropy > 7.5:
                    indicators["high_entropy_files"].append({
                        "name": entry.name,
                        "entropy": round(entropy, 2),
                        "size": stat.st_size,
                    })
                    indicators["risk_score"] += 20

                if now - stat.st_mtime < 300:
                    recent_mods.append({"name": entry.name, "modified_ago": round(now - stat.st_mtime, 1)})

                if any(kw in name_lower for kw in ransom_keywords):
                    indicators["ransom_notes"].append(entry.name)
                    indicators["risk_score"] += 50

        if len(recent_mods) > 5:
            indicators["recent_mass_modifications"] = recent_mods
            indicators["risk_score"] += 40

        if indicators["risk_score"] >= 100:
            indicators["risk_level"] = "CRITICAL"
        elif indicators["risk_score"] >= 60:
            indicators["risk_level"] = "HIGH"
        elif indicators["risk_score"] >= 30:
            indicators["risk_level"] = "MEDIUM"
    except (ValueError, OSError) as exc:
        indicators["error"] = str(exc)

    return indicators


@app.tool(
    name="analyze_file_deep",
    description="Deep forensic analysis of a file: hashes, entropy map, metadata",
)
async def tool_analyze_file_deep(filepath: str) -> str:
    metadata = extract_file_metadata(filepath)
    if "error" in metadata:
        return json.dumps(metadata, indent=2)

    entropy_map = calculate_entropy_map(filepath)
    result = {
        "metadata": metadata,
        "entropy_map": entropy_map[:50],
        "total_chunks": len(entropy_map),
        "encrypted_chunks": sum(1 for e in entropy_map if e["is_encrypted"]),
    }
    return json.dumps(result, indent=2)


@app.tool(
    name="build_timeline",
    description="Build file modification timeline for forensic reconstruction",
)
async def tool_build_timeline(directory: str) -> str:
    return json.dumps(build_timeline(directory), indent=2)


@app.tool(
    name="detect_ransomware",
    description="Comprehensive ransomware indicator detection",
)
async def tool_detect_ransomware(directory: str) -> str:
    indicators = detect_ransomware_indicators(directory)
    indicators["timestamp"] = datetime.now().isoformat()
    return json.dumps(indicators, indent=2)


@app.tool(
    name="compare_snapshots",
    description="Compare two file snapshots to detect changes",
)
async def tool_compare_snapshots(snapshot_before: str, snapshot_after: str) -> str:
    if len(snapshot_before) > 1_000_000 or len(snapshot_after) > 1_000_000:
        return json.dumps({"error": "Snapshot payload exceeds maximum size"}, indent=2)
    try:
        before = json.loads(snapshot_before)
        after = json.loads(snapshot_after)
        if not isinstance(before, dict) or not isinstance(after, dict):
            return json.dumps({"error": "Snapshots must be JSON objects"}, indent=2)
    except json.JSONDecodeError as exc:
        return json.dumps({"error": f"Invalid snapshot JSON: {exc}"}, indent=2)

    before_files = {f["name"]: f for f in before.get("files", []) if isinstance(f, dict) and "name" in f}
    after_files = {f["name"]: f for f in after.get("files", []) if isinstance(f, dict) and "name" in f}

    added = set(after_files.keys()) - set(before_files.keys())
    removed = set(before_files.keys()) - set(after_files.keys())
    modified = {
        fname
        for fname in set(before_files.keys()) & set(after_files.keys())
        if before_files[fname].get("hash") != after_files[fname].get("hash")
    }

    diff = {
        "files_added": sorted(added),
        "files_removed": sorted(removed),
        "files_modified": sorted(modified),
        "total_changes": len(added) + len(removed) + len(modified),
    }
    return json.dumps(diff, indent=2)


@app.tool(
    name="generate_forensic_report",
    description="Generate comprehensive forensic report for a directory",
)
async def tool_generate_forensic_report(directory: str) -> str:
    timeline = build_timeline(directory)
    indicators = detect_ransomware_indicators(directory)
    if "error" in indicators:
        return json.dumps(indicators, indent=2)

    valid_entries = [t for t in timeline if "error" not in t]
    total_files = len(valid_entries)
    total_size = sum(t.get("size", 0) for t in valid_entries)
    avg_entropy = sum(t.get("entropy", 0) for t in valid_entries) / max(total_files, 1)

    report: Dict[str, Any] = {
        "report_id": f"FR-{int(time.time())}",
        "timestamp": datetime.now().isoformat(),
        "directory": directory,
        "summary": {
            "total_files": total_files,
            "total_size": format_size(total_size),
            "average_entropy": round(avg_entropy, 4),
            "risk_level": indicators["risk_level"],
            "risk_score": indicators["risk_score"],
        },
        "indicators": indicators,
        "timeline": timeline,
        "recommendations": [],
    }

    if indicators["risk_level"] == "CRITICAL":
        report["recommendations"].extend([
            "IMMEDIATE: Initiate full system lockdown",
            "Suspend all suspicious processes",
            "Block all network connections",
            "Preserve forensic evidence",
        ])
    elif indicators["risk_level"] == "HIGH":
        report["recommendations"].extend([
            "Increase monitoring frequency",
            "Investigate high-entropy files",
            "Review recent file modifications",
        ])
    else:
        report["recommendations"].append("Continue normal monitoring")

    return json.dumps(report, indent=2)


async def main() -> None:
    logger.info("AutoVault Forensics MCP Server starting...")
    await app.run_stdio_async()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
