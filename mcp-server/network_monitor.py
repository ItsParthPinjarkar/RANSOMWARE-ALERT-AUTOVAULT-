"""AutoVault Network Monitor MCP Server — Network connection and port analysis."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

try:
    import psutil
except ImportError:
    psutil = None  # type: ignore[assignment]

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

logger = logging.getLogger("autovault.mcp.network")
app = MCPServer("autovault-network-monitor")


def _extract_port(addr: Optional[str]) -> Optional[int]:
    if not addr or ":" not in addr:
        return None
    try:
        return int(addr.rsplit(":", 1)[1])
    except ValueError:
        return None


def get_network_connections() -> List[Dict[str, Any]]:
    """Get active network connections."""
    if psutil is None:
        return [{"error": "psutil not installed"}]

    connections: List[Dict[str, Any]] = []
    for conn in psutil.net_connections():
        try:
            connections.append({
                "fd": conn.fd,
                "family": str(conn.family),
                "type": str(conn.type),
                "laddr": f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else None,
                "raddr": f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else None,
                "status": conn.status,
                "pid": conn.pid,
            })
        except Exception:
            continue
    return connections


def get_network_io() -> Dict[str, Any]:
    """Get network I/O statistics."""
    if psutil is None:
        return {"error": "psutil not installed"}

    io = psutil.net_io_counters()
    return {
        "bytes_sent": io.bytes_sent,
        "bytes_recv": io.bytes_recv,
        "packets_sent": io.packets_sent,
        "packets_recv": io.packets_recv,
        "errin": io.errin,
        "errout": io.errout,
        "dropin": io.dropin,
        "dropout": io.dropout,
    }


def get_listening_ports() -> List[Dict[str, Any]]:
    """Get listening ports and owning process names."""
    if psutil is None:
        return [{"error": "psutil not installed"}]

    ports: List[Dict[str, Any]] = []
    for conn in psutil.net_connections():
        if conn.status == "LISTEN" and conn.laddr:
            try:
                proc_name = psutil.Process(conn.pid).name() if conn.pid else "unknown"
            except Exception:
                proc_name = "unknown"
            ports.append({
                "port": conn.laddr.port,
                "ip": conn.laddr.ip,
                "pid": conn.pid,
                "process": proc_name,
            })
    return ports


def analyze_connection_patterns(connections: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Analyze socket connection patterns for anomalies."""
    analysis: Dict[str, Any] = {
        "total_connections": len(connections),
        "established": 0,
        "listening": 0,
        "time_wait": 0,
        "close_wait": 0,
        "foreign_ips": [],
        "high_port_count": 0,
        "suspicious_patterns": [],
    }
    foreign_ips = set()

    for conn in connections:
        status = conn.get("status", "")
        if status == "ESTABLISHED":
            analysis["established"] += 1
        elif status == "LISTEN":
            analysis["listening"] += 1
        elif status == "TIME_WAIT":
            analysis["time_wait"] += 1
        elif status == "CLOSE_WAIT":
            analysis["close_wait"] += 1

        raddr = conn.get("raddr") or ""
        if raddr:
            ip = raddr.rsplit(":", 1)[0] if ":" in raddr else raddr
            foreign_ips.add(ip)

        port = _extract_port(conn.get("laddr"))
        if port is not None and port > 49152:
            analysis["high_port_count"] += 1

    analysis["foreign_ips"] = sorted(foreign_ips)
    analysis["unique_foreign_ips"] = len(foreign_ips)

    if analysis["established"] > 100:
        analysis["suspicious_patterns"].append("High number of established connections")
    if analysis["high_port_count"] > 20:
        analysis["suspicious_patterns"].append("Many high-port connections (possible C2)")
    if analysis["close_wait"] > 10:
        analysis["suspicious_patterns"].append("Many CLOSE_WAIT connections (possible leak)")
    if analysis["unique_foreign_ips"] > 50:
        analysis["suspicious_patterns"].append("Connections to many foreign IPs (possible scan)")

    return analysis


@app.tool(name="get_network_connections", description="Get all active network connections with details")
async def tool_get_network_connections() -> str:
    return json.dumps(get_network_connections(), indent=2)


@app.tool(name="get_network_io", description="Get network I/O statistics (bytes sent/received, packets, errors)")
async def tool_get_network_io() -> str:
    return json.dumps(get_network_io(), indent=2)


@app.tool(name="get_listening_ports", description="Get all listening ports and their associated processes")
async def tool_get_listening_ports() -> str:
    return json.dumps(get_listening_ports(), indent=2)


@app.tool(name="analyze_network", description="Analyze network patterns for anomalies and suspicious activity")
async def tool_analyze_network() -> str:
    connections = get_network_connections()
    analysis = analyze_connection_patterns(connections)
    analysis["timestamp"] = datetime.now().isoformat()
    return json.dumps(analysis, indent=2)


@app.tool(
    name="check_suspicious_connections",
    description="Check for connections to known suspicious ports or patterns",
)
async def tool_check_suspicious_connections(suspicious_ports: Optional[List[int]] = None) -> str:
    ports_list = suspicious_ports if suspicious_ports is not None else [4444, 5555, 6666, 7777, 8888, 9999, 1234, 31337]
    connections = get_network_connections()

    suspicious = []
    for conn in connections:
        port = _extract_port(conn.get("raddr"))
        if port is not None and port in ports_list:
            suspicious.append({"connection": conn, "reason": f"Connected to suspicious port {port}"})

    result = {
        "suspicious_connections": suspicious,
        "total_checked": len(connections),
        "suspicious_count": len(suspicious),
        "suspicious_ports_checked": ports_list,
    }
    return json.dumps(result, indent=2)


async def main() -> None:
    logger.info("AutoVault Network Monitor MCP Server starting...")
    await app.run_stdio_async()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
