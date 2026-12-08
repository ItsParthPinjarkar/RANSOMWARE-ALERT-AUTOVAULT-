"""Harmless simulated file-activity and ransomware-pattern generator for demos and tests."""

from __future__ import annotations

import datetime
import logging
import os
import random
import threading
import time
from typing import Optional

logger = logging.getLogger("autovault.ransim")
_normal_stop_event = threading.Event()


def setup_test_vault(folder: str) -> None:
    """Create sample baseline files in folder and clear prior .locked demo artifacts."""
    os.makedirs(folder, exist_ok=True)
    with os.scandir(folder) as entries:
        for entry in entries:
            if entry.is_file() and entry.name.endswith(".locked"):
                try:
                    os.remove(entry.path)
                except OSError as exc:
                    logger.debug("Could not remove %s: %s", entry.path, exc)

    files = [
        "README.txt", "document.docx", "report.pdf",
        "config.json", "keys.txt", "database.sql",
        "backup.zip", "invoice.xlsx", "photo.jpg", "source.py",
    ]
    for filename in files:
        filepath = os.path.join(folder, filename)
        with open(filepath, "w", encoding="utf-8") as fh:
            prefix = "# " if filename.endswith(".py") else ""
            fh.write(f"{prefix}Sample content for {filename}\n{prefix}Generated at {datetime.datetime.now().isoformat()}")


def _ransim_thread(folder: str, speed: float) -> None:
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if entry.is_file() and not entry.name.endswith(".locked"):
                    try:
                        with open(entry.path, "rb") as fh:
                            data = fh.read()

                        # Harmless XOR simulation + random padding bytes to simulate high-entropy ransomware output
                        encrypted = bytearray(b ^ 0x42 for b in data)
                        encrypted.extend(os.urandom(256))

                        locked_path = entry.path + ".locked"
                        with open(locked_path, "wb") as fh:
                            fh.write(encrypted)

                        os.remove(entry.path)
                        logger.info("Simulated encryption on %s -> %s", entry.name, os.path.basename(locked_path))
                        time.sleep(speed)
                    except OSError as exc:
                        logger.warning("Simulator failed on %s: %s", entry.name, exc)
    except OSError as exc:
        logger.warning("Simulator directory error on %s: %s", folder, exc)


def simulate_ransomware(folder: str, speed: float = 0.15) -> threading.Thread:
    """Run harmless ransomware-like extension-rename simulation in a daemon thread."""
    t = threading.Thread(target=_ransim_thread, args=(folder, speed), daemon=True)
    t.start()
    return t


def _normal_activity_thread(folder: str, stop_event: threading.Event, max_ticks: Optional[int] = None) -> None:
    ticks = 0
    while not stop_event.is_set():
        if max_ticks is not None and ticks >= max_ticks:
            break
        try:
            files = [
                f for f in os.listdir(folder)
                if os.path.isfile(os.path.join(folder, f)) and not f.endswith(".locked")
            ]
            if files:
                target = random.choice(files)
                with open(os.path.join(folder, target), "a", encoding="utf-8") as fh:
                    fh.write(f"\nAppended at {datetime.datetime.now().isoformat()}")
        except OSError as exc:
            logger.debug("Normal activity tick skipped: %s", exc)
        ticks += 1
        stop_event.wait(random.uniform(1.0, 3.0))


def simulate_normal_activity(folder: str, max_ticks: Optional[int] = None) -> threading.Thread:
    """Simulate benign file appends until stop_normal_activity() or max_ticks."""
    _normal_stop_event.clear()
    t = threading.Thread(
        target=_normal_activity_thread,
        args=(folder, _normal_stop_event, max_ticks),
        daemon=True,
    )
    t.start()
    return t


def stop_normal_activity() -> None:
    """Signal running normal-activity background simulation thread to stop."""
    _normal_stop_event.set()
