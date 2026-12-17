"""Read-only access to one archived FPL capture run (DATA_FLOW 3.3–3.5, I-7)."""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_RUN_ID = re.compile(r"^(\d{8}T\d{6})(\.\d{1,6})?Z$")


class ArchiveError(Exception):
    """The archive cannot be read as a run. Carries the diagnostic kind to record."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


def parse_run_id(run_id: str) -> dt.datetime:
    """Run IDs compared as parsed UTC times, not strings (I-6)."""
    m = _RUN_ID.match(run_id)
    if not m:
        raise ArchiveError("unexpected_structure", f"not a run ID: {run_id!r}")
    base = dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S").replace(tzinfo=dt.UTC)
    micro = int((m.group(2) or ".0")[1:].ljust(6, "0"))
    return base.replace(microsecond=micro)


def fixed_width(moment: dt.datetime) -> str:
    """R-3 fixed-width UTC text."""
    return moment.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def find_manifest(archive_root: Path, run_id: str) -> Path:
    matches = sorted(archive_root.glob(f"*/runs/{run_id}.json"))
    if len(matches) != 1:
        raise ArchiveError("integrity_failure", f"expected one manifest for run {run_id}, found {len(matches)}")
    return matches[0]


@dataclass(frozen=True)
class ArchivedFile:
    endpoint: str
    key: str | None
    label: str | None  # v2 data_finality label; None for v1
    body: Any          # parsed JSON


@dataclass(frozen=True)
class ArchivedRun:
    run_id: str
    manifest: dict[str, Any]
    files: tuple[ArchivedFile, ...]

    @property
    def manifest_version(self) -> int:
        return int(self.manifest.get("manifest_version", 1))

    def of(self, endpoint: str) -> list[ArchivedFile]:
        return [f for f in self.files if f.endpoint == endpoint]


def load_manifest(archive_root: Path, run_id: str) -> dict[str, Any]:
    path = find_manifest(archive_root, run_id)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ArchiveError("integrity_failure", f"manifest unreadable: {exc}") from exc


def read_run(archive_root: Path, run_id: str, *, only_keys: set[str] | None = None) -> ArchivedRun:
    """Integrity check (I-7) while reading: every listed file present, decompresses, parses,
    and its SHA-256 over the uncompressed body matches manifest and sidecar. Never writes.

    ``only_keys`` limits element-summary files (subset dry runs only)."""
    manifest = load_manifest(archive_root, run_id)
    entries = manifest.get("files")
    if not isinstance(entries, list) or not entries:
        raise ArchiveError("unexpected_structure", "manifest has no file list")
    files = []
    for entry in entries:
        if only_keys is not None and entry.get("endpoint") == "element-summary" and entry.get("key") not in only_keys:
            continue
        files.append(_read_entry(archive_root, entry))
    return ArchivedRun(run_id, manifest, tuple(files))


def _read_entry(root: Path, entry: dict[str, Any]) -> ArchivedFile:
    try:
        path, sidecar_path, expected = root / entry["path"], root / entry["sidecar"], entry["sha256"]
    except (KeyError, TypeError) as exc:
        raise ArchiveError("unexpected_structure", f"malformed manifest entry: {entry!r}") from exc
    try:
        raw = gzip.decompress(path.read_bytes())
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    except (OSError, EOFError, gzip.BadGzipFile, ValueError) as exc:
        raise ArchiveError("integrity_failure", f"{entry['path']}: missing or unreadable ({exc})") from exc
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected or sidecar.get("hash", {}).get("value") != expected:
        raise ArchiveError("integrity_failure", f"{entry['path']}: SHA-256 does not match manifest and sidecar")
    try:
        body = json.loads(raw)
    except ValueError as exc:
        raise ArchiveError("integrity_failure", f"{entry['path']}: not valid JSON") from exc
    label = entry.get("data_finality")
    if label is not None and sidecar.get("data_finality") != label:
        raise ArchiveError("integrity_failure", f"{entry['path']}: finality label differs between manifest and sidecar")
    return ArchivedFile(entry.get("endpoint"), entry.get("key"), label, body)
