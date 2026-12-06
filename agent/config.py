"""Centralized environment-driven configuration for the AutoVault agent."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List


def _parse_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("true", "1", "yes", "on")


ROOT_DIR = Path(__file__).resolve().parent.parent

WATCH_FOLDER: str = os.environ.get("WATCH_FOLDER", "./test_vault")
ENTROPY_THRESHOLD: float = float(os.environ.get("ENTROPY_THRESHOLD", "7.8"))
IO_VELOCITY_THRESHOLD: int = int(os.environ.get("IO_VELOCITY_THRESHOLD", "50"))
MAX_SCAN_FILE_BYTES: int = int(os.environ.get("MAX_SCAN_FILE_BYTES", "10485760"))

WS_HOST: str = os.environ.get("WS_HOST", "localhost")
WS_PORT: int = int(os.environ.get("WS_PORT", "8765"))
WS_AUTH_TOKEN: str = os.environ.get("WS_AUTH_TOKEN", "")
ALLOWED_ORIGINS: List[str] = [
    o.strip()
    for o in os.environ.get(
        "ALLOWED_ORIGINS",
        "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if o.strip()
]

ALLOWED_BASE_DIR: str = os.environ.get("ALLOWED_BASE_DIR", str(ROOT_DIR))

PINATA_API_KEY: str = os.environ.get("PINATA_API_KEY", "")
PINATA_SECRET: str = os.environ.get("PINATA_SECRET", "")
RPC_URL: str = os.environ.get("RPC_URL", "https://rpc-amoy.polygon.technology")
CONTRACT_ADDRESS: str = os.environ.get("CONTRACT_ADDRESS", "")
PRIVATE_KEY: str = os.environ.get("PRIVATE_KEY", "")
DEMO_MODE: bool = _parse_bool(os.environ.get("DEMO_MODE", "True"), default=True)
LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO").upper()
