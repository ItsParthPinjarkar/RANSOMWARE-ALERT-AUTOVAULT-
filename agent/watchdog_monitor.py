"""Real-time filesystem monitor computing Shannon entropy, I/O velocity, and extension churn."""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional

from security_utils import calculate_file_entropy_safe

logger = logging.getLogger("autovault.watchdog")

SUSPICIOUS_EXTENSIONS = (".locked", ".encrypted", ".enc", ".crypt", ".crypted", ".ransom", ".wncry")


def calculate_entropy(filepath: str) -> float:
    """Calculate bounded Shannon entropy of a file."""
    return calculate_file_entropy_safe(filepath)


class FileWatcher:
    """Background polling file monitor tracking causal entropy, I/O velocity, and extension churn."""

    def __init__(self, watch_folder: str):
        self.watch_folder = watch_folder
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.file_states: Dict[str, Dict[str, float]] = {}
        self.io_events: List[float] = []
        self.current_entropy: float = 3.2
        self.current_io_velocity: int = 0
        self.current_extension_churn: int = 0
        self.files_scanned: int = 0
        self._initialized: bool = False
        self._lock = threading.Lock()

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)

    def _monitor_loop(self) -> None:
        os.makedirs(self.watch_folder, exist_ok=True)

        while self.running:
            now = time.time()
            try:
                current_files: Dict[str, Dict[str, float]] = {}
                scanned = 0
                max_entropy = 0.0
                ext_churn = 0
                new_events = 0

                with os.scandir(self.watch_folder) as entries:
                    for entry in entries:
                        if not entry.is_file():
                            continue
                        scanned += 1
                        stat = entry.stat()
                        mtime = stat.st_mtime
                        size = float(stat.st_size)
                        current_files[entry.name] = {"mtime": mtime, "size": size}

                        if self._initialized and (
                            entry.name not in self.file_states
                            or self.file_states[entry.name]["mtime"] != mtime
                            or self.file_states[entry.name]["size"] != size
                        ):
                            new_events += 1
                            ent = calculate_entropy(entry.path)
                            if ent > max_entropy:
                                max_entropy = ent

                        if self._initialized and entry.name.lower().endswith(SUSPICIOUS_EXTENSIONS):
                            if entry.name not in self.file_states:
                                ext_churn += 1

                with self._lock:
                    self.io_events = [ts for ts in self.io_events if now - ts <= 1.0]
                    if new_events:
                        self.io_events.extend([now] * new_events)
                    self.file_states = current_files
                    self.files_scanned = scanned
                    self._initialized = True
                    if max_entropy > 0:
                        self.current_entropy = max_entropy
                    self.current_io_velocity = len(self.io_events)
                    self.current_extension_churn += ext_churn

            except OSError as exc:
                logger.warning("Monitor scan error on %s: %s", self.watch_folder, exc)

            time.sleep(0.2)

    def get_telemetry(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "entropy": float(self.current_entropy),
                "io_velocity": int(self.current_io_velocity),
                "extension_churn": int(self.current_extension_churn),
                "files_scanned": int(self.files_scanned),
                "active_process": "watchdog_monitor.py",
                "pid": os.getpid(),
            }
