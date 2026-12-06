"""Safe containment enforcer with self-PID guard and demo-mode isolation."""

from __future__ import annotations

import logging
import os
import subprocess
from typing import Any, Dict

import psutil

try:
    import config
except ImportError:
    config = None

logger = logging.getLogger("autovault.enforcer")


def suspend_process(pid: int) -> bool:
    """Suspend a non-self process by PID; never suspends the monitoring agent itself."""
    if not isinstance(pid, int) or pid <= 0 or pid == os.getpid():
        return False
    try:
        proc = psutil.Process(pid)
        proc.suspend()
        return True
    except psutil.NoSuchProcess:
        return False
    except (psutil.AccessDenied, AttributeError):
        if os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            except (subprocess.SubprocessError, OSError) as exc:
                logger.warning("taskkill fallback failed for PID %s: %s", pid, exc)
                return False
        return False
    except psutil.Error as exc:
        logger.warning("Process suspend error for PID %s: %s", pid, exc)
        return False


def block_all_network() -> bool:
    """Block inbound/outbound Windows Firewall traffic for emergency containment."""
    if os.name != "nt":
        return False
    try:
        subprocess.run(
            ["netsh", "advfirewall", "firewall", "add", "rule",
             "name=AutoVault_Emergency", "dir=out", "action=block", "protocol=any"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["netsh", "advfirewall", "firewall", "add", "rule",
             "name=AutoVault_Emergency", "dir=in", "action=block", "protocol=any"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except (subprocess.SubprocessError, OSError) as exc:
        logger.warning("Firewall block failed (admin privileges required): %s", exc)
        return False


def restore_network() -> bool:
    """Remove emergency firewall rules created by block_all_network."""
    if os.name != "nt":
        return False
    try:
        subprocess.run(
            ["netsh", "advfirewall", "firewall", "delete", "rule", "name=AutoVault_Emergency"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def execute_lockdown(pid: int, cid: str) -> Dict[str, Any]:
    """Execute containment; simulates safely when DEMO_MODE is enabled."""
    demo_mode = getattr(config, "DEMO_MODE", True) if config else True
    if demo_mode:
        logger.info("Simulated lockdown executed (DEMO_MODE=True) for PID=%s CID=%s", pid, cid)
        return {
            "suspended": True,
            "network_blocked": True,
            "pid": pid,
            "cid": cid,
            "simulated": True,
        }

    suspended = suspend_process(pid)
    network_blocked = block_all_network()
    return {
        "suspended": suspended,
        "network_blocked": network_blocked,
        "pid": pid,
        "cid": cid,
        "simulated": False,
    }
