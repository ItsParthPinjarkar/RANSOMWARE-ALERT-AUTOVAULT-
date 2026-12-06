#!/usr/bin/env python3
"""Unified single-command launcher for AutoVault / Ransomware Alert.

Starts:
  1. AutoVault WebSocket monitoring agent (ws://localhost:8765)
  2. Dual-stack IPv4+IPv6 static web UI & SOC dashboard server (http://localhost:8080)
  3. FastAPI backend API (http://127.0.0.1:8000)

Usage:
  python run.py
"""

from __future__ import annotations

import argparse
import http.server
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import List

ROOT_DIR = Path(__file__).resolve().parent
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("autovault.launcher")


def load_dotenv(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from .env without overriding existing environment."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        logger.debug("HTTP %s", format % args)


class _IPv6Server(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6


def start_web_servers(port: int) -> List[http.server.ThreadingHTTPServer]:
    """Start IPv4 (127.0.0.1) and IPv6 (::1) HTTP servers so localhost works on all browsers."""
    servers: List[http.server.ThreadingHTTPServer] = []
    s4 = http.server.ThreadingHTTPServer(("127.0.0.1", port), _QuietHandler)
    threading.Thread(target=s4.serve_forever, daemon=True).start()
    servers.append(s4)
    logger.info("Web UI IPv4 listening at http://127.0.0.1:%d/dashboard/", port)

    try:
        s6 = _IPv6Server(("::1", port), _QuietHandler)
        threading.Thread(target=s6.serve_forever, daemon=True).start()
        servers.append(s6)
        logger.info("Web UI IPv6 listening at http://localhost:%d/dashboard/", port)
    except OSError as exc:
        logger.warning("IPv6 ::1 HTTP bind skipped (%s); IPv4 127.0.0.1 remains active.", exc)
    return servers


def main() -> int:
    load_dotenv(ROOT_DIR / ".env")
    parser = argparse.ArgumentParser(description="Run AutoVault Ransomware Alert locally")
    parser.add_argument("--web-port", type=int, default=int(os.environ.get("WEB_PORT", "8080")))
    parser.add_argument("--api-port", type=int, default=int(os.environ.get("API_PORT", "8000")))
    parser.add_argument("--api-host", default=os.environ.get("API_HOST", "127.0.0.1"))
    parser.add_argument("--no-api", action="store_true", help="Skip starting FastAPI search/eval API")
    args = parser.parse_args()

    procs: List[subprocess.Popen] = []
    web_servers: List[http.server.ThreadingHTTPServer] = []
    stop_event = threading.Event()

    def _shutdown(*_args) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    try:
        agent_env = os.environ.copy()
        agent_proc = subprocess.Popen(
            [sys.executable, "-u", "main.py"],
            cwd=str(ROOT_DIR / "agent"),
            env=agent_env,
        )
        procs.append(agent_proc)
        logger.info("Started AutoVault WebSocket agent (pid=%d) on ws://localhost:%s",
                    agent_proc.pid, os.environ.get("WS_PORT", "8765"))

        if not args.no_api:
            api_proc = subprocess.Popen(
                [sys.executable, "-u", "-m", "uvicorn", "app.main:app",
                 "--host", args.api_host, "--port", str(args.api_port)],
                cwd=str(ROOT_DIR),
                env=os.environ.copy(),
            )
            procs.append(api_proc)
            logger.info("Started FastAPI backend (pid=%d) at http://127.0.0.1:%d/docs",
                        api_proc.pid, args.api_port)

        web_servers = start_web_servers(args.web_port)
        logger.info("Open Cyberpunk SOC Dashboard: http://localhost:%d/dashboard/", args.web_port)
        logger.info("Open Integrated Console:      http://localhost:%d/", args.web_port)

        while not stop_event.is_set():
            for p in procs:
                code = p.poll()
                if code is not None:
                    logger.error("Child process pid=%d exited unexpectedly with code %d", p.pid, code)
                    return code
            time.sleep(0.5)
    finally:
        for srv in web_servers:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        logger.info("All local AutoVault services stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
