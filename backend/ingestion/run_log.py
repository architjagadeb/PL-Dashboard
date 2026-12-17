"""S4: one structured JSON line per ingestion outcome (T-9, I-4). Local file, git-ignored."""

from __future__ import annotations

import json
import logging
from pathlib import Path

_logger = logging.getLogger("pl_dashboard.ingestion")


def configure(log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if not any(getattr(h, "baseFilename", None) == str(log_path.resolve()) for h in _logger.handlers):
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        _logger.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def record(**fields) -> None:
    _logger.info(json.dumps(fields, sort_keys=True, default=str))
