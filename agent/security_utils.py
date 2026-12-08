"""Shared security, path-validation, entropy, and log-redaction helpers."""

from __future__ import annotations

import logging
import math
import os
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger("autovault.security")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAX_DEFAULT_READ_BYTES = int(os.environ.get("MAX_SCAN_FILE_BYTES", "10485760"))  # 10 MB

_SECRET_LOG_PATTERNS = [
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{12,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{12,}"),
    re.compile(r"sk-(or-v1-|proj-)?[A-Za-z0-9\-_]{16,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"\b0x[a-fA-F0-9]{64}\b"),
]


def mask_sensitive(text: str) -> str:
    """Redact credential-like tokens and 64-hex private keys before logging."""
    masked = str(text)
    for rx in _SECRET_LOG_PATTERNS:
        masked = rx.sub("[REDACTED]", masked)
    return masked


def resolve_safe_path(raw_path: str, allowed_base: Optional[str | Path] = None) -> Path:
    """Resolve raw_path safely and enforce containment inside allowed_base."""
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise ValueError("Path must be a non-empty string")
    if "\x00" in raw_path:
        raise ValueError("Invalid null byte in path")

    base_raw = allowed_base if allowed_base is not None else os.environ.get("ALLOWED_BASE_DIR", str(PROJECT_ROOT))
    base_dir = Path(base_raw).resolve()
    normalized = raw_path.strip().replace("\\", "/")
    candidate = Path(normalized)
    if not candidate.is_absolute():
        candidate = base_dir / candidate
    resolved = candidate.resolve()

    if not resolved.is_relative_to(base_dir):
        raise ValueError(f"Access denied: path '{raw_path}' escapes allowed base '{base_dir}'")
    return resolved


def calculate_shannon_entropy_bytes(data: bytes) -> float:
    """Compute Shannon entropy (bits per byte, 0.0 to 8.0) for a byte buffer."""
    if not data:
        return 0.0
    counts = [0] * 256
    for byte in data:
        counts[byte] += 1
    length = len(data)
    entropy = 0.0
    for count in counts:
        if count:
            p = count / length
            entropy -= p * math.log2(p)
    return entropy


def calculate_file_entropy_safe(filepath: str | Path, max_bytes: int = MAX_DEFAULT_READ_BYTES) -> float:
    """Read up to max_bytes from a file and return Shannon entropy safely."""
    try:
        with open(filepath, "rb") as fh:
            data = fh.read(max_bytes)
        return calculate_shannon_entropy_bytes(data)
    except OSError as exc:
        logger.debug("Entropy read skipped for %s: %s", filepath, exc)
        return 0.0
