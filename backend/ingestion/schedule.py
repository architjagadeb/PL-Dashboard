"""launchd schedule for the daily update (Phase 4 task 12; OQ-02 decided 2026-12-17).

    python -m backend.ingestion.schedule show       # print the plist; changes nothing
    python -m backend.ingestion.schedule install    # write it to ~/Library/LaunchAgents and load it
    python -m backend.ingestion.schedule status     # is it loaded; last exit code
    python -m backend.ingestion.schedule uninstall  # unload and remove it

A user LaunchAgent runs `python -m backend.ingestion.update` daily at 06:00 local time. If the Mac
is asleep then, launchd runs it once on wake. It does not run while the Mac is shut down.
"""

from __future__ import annotations

import argparse
import os
import plistlib
import subprocess
import sys
from pathlib import Path

from backend.ingestion.update import REPO

LABEL = "local.pl-dashboard.update"
HOUR, MINUTE = 6, 0


def agent_path() -> Path:
    return Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"


def plist(repo: Path = REPO, python: Path | None = None) -> dict:
    python = python or repo / ".venv/bin/python"
    logs = repo / "data/logs"
    return {
        "Label": LABEL,
        "ProgramArguments": [str(python), "-m", "backend.ingestion.update"],
        "WorkingDirectory": str(repo),
        "StartCalendarInterval": {"Hour": HOUR, "Minute": MINUTE},
        "RunAtLoad": False,
        "ProcessType": "Background",
        "StandardOutPath": str(logs / "update.out.log"),
        "StandardErrorPath": str(logs / "update.err.log"),
    }


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.ingestion.schedule", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["show", "install", "status", "uninstall"])
    action = parser.parse_args(argv).action
    domain, path = f"gui/{os.getuid()}", agent_path()
    if action == "show":
        sys.stdout.write(plistlib.dumps(plist()).decode())
        return 0
    if action == "install":
        if not (REPO / ".venv/bin/python").exists():
            print("no .venv: run `uv sync` first")
            return 1
        (REPO / "data/logs").mkdir(parents=True, exist_ok=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        _launchctl("bootout", f"{domain}/{LABEL}")  # replace an older version, if loaded
        path.write_bytes(plistlib.dumps(plist()))
        result = _launchctl("bootstrap", domain, str(path))
        print(result.stderr.strip() or f"installed: {path}, daily at {HOUR:02d}:{MINUTE:02d}")
        return result.returncode
    if action == "status":
        result = _launchctl("print", f"{domain}/{LABEL}")
        if result.returncode != 0:
            print("not loaded")
            return 1
        keep = ("state =", "last exit code", "runs =")
        print("\n".join(line.strip() for line in result.stdout.splitlines() if line.strip().startswith(keep)))
        return 0
    _launchctl("bootout", f"{domain}/{LABEL}")
    path.unlink(missing_ok=True)
    print(f"removed: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
