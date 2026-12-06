"""AutoVault real-time ransomware monitoring daemon and WebSocket server."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any, Dict, Set

import websockets

import config
import ransim
from brain import ThreatBrain
from enforcer import execute_lockdown, restore_network
from security_utils import mask_sensitive, resolve_safe_path
from vault import BlockchainVault
from watchdog_monitor import FileWatcher

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("autovault.agent")
# Suppress noisy handshake tracebacks from local TCP port probes
logging.getLogger("websockets").setLevel(logging.CRITICAL)


class AutoVaultAgent:
    """Coordinates FileWatcher telemetry, ThreatBrain scoring, Vault snapshots, and WebSocket clients."""

    def __init__(self, watch_folder: str | None = None) -> None:
        raw_folder = watch_folder or config.WATCH_FOLDER
        # Allow relative ./test_vault inside agent/ or workspace via resolve_safe_path
        base = os.path.dirname(os.path.abspath(__file__)) if not os.path.isabs(raw_folder) else config.ALLOWED_BASE_DIR
        self.watch_folder = str(resolve_safe_path(raw_folder, allowed_base=base))
        self.brain = ThreatBrain()
        self.watcher = FileWatcher(self.watch_folder)
        self.vault = BlockchainVault()
        self.lockdown_active = False
        self.lockdown_timer = 0.0
        self.connected_clients: Set[Any] = set()

    async def broadcast(self, message: Dict[str, Any]) -> None:
        if self.connected_clients:
            msg_str = json.dumps(message)
            await asyncio.gather(
                *[client.send(msg_str) for client in list(self.connected_clients)],
                return_exceptions=True,
            )

    async def log(self, message: str, level: str = "INFO") -> None:
        safe_msg = mask_sensitive(message)
        lvl = getattr(logging, level.upper(), logging.INFO)
        logger.log(lvl, "%s", safe_msg)
        await self.broadcast({
            "type": "log",
            "ts": time.time(),
            "level": level.upper(),
            "message": safe_msg,
        })

    async def handle_client(self, websocket: Any) -> None:
        # Optional Origin allowlist check when Origin header is present
        origin = None
        if hasattr(websocket, "request") and websocket.request is not None:
            origin = websocket.request.headers.get("Origin")
        if origin and config.ALLOWED_ORIGINS and origin not in config.ALLOWED_ORIGINS:
            logger.warning("Rejected WebSocket connection from disallowed origin: %s", origin)
            await websocket.close(code=1008, reason="Origin not allowed")
            return

        self.connected_clients.add(websocket)
        try:
            telemetry = self.watcher.get_telemetry()
            analysis = self.brain.analyze(
                telemetry["entropy"],
                telemetry["io_velocity"],
                telemetry["extension_churn"],
            )
            await websocket.send(json.dumps({
                "type": "telemetry",
                "ts": time.time(),
                "entropy": telemetry["entropy"],
                "io_velocity": telemetry["io_velocity"],
                "extension_churn": telemetry["extension_churn"],
                "anomaly_score": analysis["anomaly_score"],
                "is_threat": analysis["is_threat"],
                "threat_level": analysis["threat_level"],
                "active_process": telemetry["active_process"],
                "pid": telemetry["pid"],
                "files_scanned": telemetry["files_scanned"],
            }))
            vault_status = self.vault.get_status()
            if vault_status.get("latest_cid"):
                await websocket.send(json.dumps({
                    "type": "vault",
                    "ts": time.time(),
                    "cid": vault_status["latest_cid"],
                    "tx_hash": vault_status["latest_tx"],
                    "block_number": vault_status["block_number"],
                }))

            async for message in websocket:
                if len(message) > 4096:
                    await websocket.send(json.dumps({"type": "error", "message": "Payload too large"}))
                    continue
                try:
                    data = json.loads(message)
                    if not isinstance(data, dict):
                        await websocket.send(json.dumps({"type": "error", "message": "Invalid JSON object"}))
                        continue
                    if config.WS_AUTH_TOKEN and data.get("token") != config.WS_AUTH_TOKEN:
                        await websocket.send(json.dumps({"type": "error", "message": "Unauthorized"}))
                        continue

                    action = data.get("action")
                    if action == "simulate_attack":
                        await self.log("Starting ransomware simulation...")
                        ransim.simulate_ransomware(self.watch_folder)
                    elif action == "manual_snapshot":
                        cid = self.vault.take_snapshot(self.watch_folder)
                        vault_status = self.vault.get_status()
                        await self.broadcast({
                            "type": "vault",
                            "ts": time.time(),
                            "cid": cid,
                            "tx_hash": vault_status.get("latest_tx") or "local-snapshot",
                            "block_number": vault_status.get("block_number", 0),
                        })
                        await self.log(f"Manual snapshot recorded: {cid}")
                    elif action == "lockdown":
                        cid = self.vault.take_snapshot(self.watch_folder)
                        lockdown_result = execute_lockdown(os.getpid(), cid)
                        tx_hash = self.vault.trigger_lockdown_contract(cid)
                        self.lockdown_active = True
                        self.lockdown_timer = time.time() + 20.0
                        await self.broadcast({
                            "type": "lockdown",
                            "ts": time.time(),
                            "pid": os.getpid(),
                            "suspended": lockdown_result["suspended"],
                            "network_blocked": lockdown_result["network_blocked"],
                            "cid": cid,
                            "tx_hash": tx_hash,
                        })
                    elif action == "reset":
                        await self.log("Resetting environment...")
                        restore_network()
                        self.lockdown_active = False
                        self.watcher.current_extension_churn = 0
                        self.watcher.current_entropy = 3.2
                        ransim.setup_test_vault(self.watch_folder)
                        await self.log("Environment reset complete.")
                    else:
                        await websocket.send(json.dumps({"type": "error", "message": f"Unsupported action: {action}"}))
                except json.JSONDecodeError:
                    await websocket.send(json.dumps({"type": "error", "message": "Malformed JSON"}))
        finally:
            self.connected_clients.discard(websocket)

    async def main_loop(self) -> None:
        self.watcher.start()
        await asyncio.sleep(0.3)
        await self.log("AutoVault Agent Started. Monitoring active.")

        while True:
            now = time.time()
            if self.lockdown_active and now > self.lockdown_timer:
                self.lockdown_active = False
                self.watcher.current_extension_churn = 0
                await self.log("Lockdown cooldown expired.")

            telemetry = self.watcher.get_telemetry()
            analysis = self.brain.analyze(
                telemetry["entropy"],
                telemetry["io_velocity"],
                telemetry["extension_churn"],
            )

            await self.broadcast({
                "type": "telemetry",
                "ts": now,
                "entropy": telemetry["entropy"],
                "io_velocity": telemetry["io_velocity"],
                "extension_churn": telemetry["extension_churn"],
                "anomaly_score": analysis["anomaly_score"],
                "is_threat": analysis["is_threat"],
                "threat_level": analysis["threat_level"],
                "active_process": telemetry["active_process"],
                "pid": telemetry["pid"],
                "files_scanned": telemetry["files_scanned"],
            })

            if analysis["is_threat"] and not self.lockdown_active:
                await self.log("THREAT DETECTED! Initiating lockdown...", "CRITICAL")
                await self.broadcast({
                    "type": "threat",
                    "ts": now,
                    "entropy": telemetry["entropy"],
                    "io_velocity": telemetry["io_velocity"],
                    "process": telemetry["active_process"],
                    "pid": telemetry["pid"],
                })

                cid = self.vault.take_snapshot(self.watch_folder)
                lockdown_result = execute_lockdown(telemetry["pid"], cid)
                tx_hash = self.vault.trigger_lockdown_contract(cid)
                vault_status = self.vault.get_status()

                await self.broadcast({
                    "type": "lockdown",
                    "ts": now,
                    "pid": telemetry["pid"],
                    "suspended": lockdown_result["suspended"],
                    "network_blocked": lockdown_result["network_blocked"],
                    "cid": cid,
                    "tx_hash": tx_hash,
                })
                await self.broadcast({
                    "type": "vault",
                    "ts": now,
                    "cid": cid,
                    "tx_hash": tx_hash,
                    "block_number": vault_status["block_number"],
                })

                self.lockdown_active = True
                self.lockdown_timer = now + 20.0
                await self.log(f"Lockdown complete. CID: {cid}, TX: {tx_hash}")

            await asyncio.sleep(0.5)


async def main() -> None:
    logger.info("AutoVault Agent starting...")
    agent = AutoVaultAgent()
    ransim.setup_test_vault(agent.watch_folder)
    ransim.simulate_normal_activity(agent.watch_folder)

    server = await websockets.serve(agent.handle_client, config.WS_HOST, config.WS_PORT)
    logger.info("WebSocket server listening on ws://%s:%d", config.WS_HOST, config.WS_PORT)

    try:
        await agent.main_loop()
    except (asyncio.CancelledError, KeyboardInterrupt):
        pass
    finally:
        ransim.stop_normal_activity()
        agent.watcher.stop()
        restore_network()
        server.close()
        await server.wait_closed()
        logger.info("AutoVault Agent shutdown gracefully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
