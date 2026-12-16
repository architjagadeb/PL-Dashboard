#!/usr/bin/env python3
"""
tests/test_archive_fpl_raw.py - Tests for scripts/archive_fpl_raw.py.

Uses only the standard library and a local mock FPL server; no real API calls.
The existing archive under data/raw/fpl/ is only read, never written.

Run from the repository root:
  python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import datetime
import gzip
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import archive_fpl_raw as arc  # noqa: E402

EXISTING_RUN_ID = "20261216T154842Z"
EXISTING_ARCHIVE = REPO_ROOT / "data" / "raw" / "fpl"


def make_events(current_gw: int, current_checked: bool) -> list[dict[str, Any]]:
    """Gameweeks 1..current_gw-1 final, current_gw finished as given, the rest future."""
    events = []
    for gw in range(1, 6):
        events.append({
            "id": gw,
            "deadline_time": f"2026-08-{10 + gw:02d}T17:30:00Z",
            "finished": gw < current_gw or (gw == current_gw and current_checked),
            "data_checked": gw < current_gw or (gw == current_gw and current_checked),
            "is_current": gw == current_gw,
            "is_previous": gw == current_gw - 1,
            "is_next": gw == current_gw + 1,
        })
    return events


class MockFPL:
    """Local HTTP server that imitates the four FPL endpoints the archiver uses."""

    def __init__(self) -> None:
        self.state: dict[str, Any] = {
            "events": make_events(3, True),
            "players": [1, 2, 3],
            "summary_delay": 0.0,
        }
        self.hits: list[tuple[str, float]] = []
        self.plan: dict[str, list[tuple[int, dict[str, str]]]] = {}
        mock_server = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def do_GET(self) -> None:
                mock_server.hits.append((self.path, time.monotonic()))
                planned = mock_server.plan.get(self.path)
                if planned:
                    code, headers = planned.pop(0)
                    if code != 200:
                        self.send_response(code)
                        for key, value in headers.items():
                            self.send_header(key, value)
                        self.end_headers()
                        return
                body = mock_server.body_for(self.path)
                if body is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/api/"

    def body_for(self, path: str) -> bytes | None:
        parts = [p for p in path.split("/") if p]
        if parts[:1] != ["api"]:
            return None
        parts = parts[1:]
        if parts == ["bootstrap-static"]:
            payload: Any = {
                "events": self.state["events"],
                "elements": [{"id": pid, "minutes": 90} for pid in self.state["players"]],
            }
        elif parts == ["fixtures"]:
            payload = [{"id": 1, "event": 1, "finished": True}]
        elif len(parts) == 3 and parts[0] == "event" and parts[2] == "live":
            payload = {"elements": [{"id": 1, "stats": {"minutes": 90}}], "gw": int(parts[1])}
        elif len(parts) == 2 and parts[0] == "element-summary":
            time.sleep(self.state["summary_delay"])
            payload = {"history": [{"round": 1, "minutes": 90}], "history_past": [],
                       "fixtures": [], "player": int(parts[1])}
        elif parts == ["ok"]:
            payload = {"ok": True}
        else:
            return None
        # Deliberately unusual formatting, to prove bodies are stored byte for byte.
        return json.dumps(payload, indent=1).encode("utf-8") + b"\n"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


class ArchiveTestCase(unittest.TestCase):
    """Base class: one mock server per test, a temp archive dir, patched base URL."""

    def setUp(self) -> None:
        self.fpl = MockFPL()
        self.tmp = Path(tempfile.mkdtemp(prefix="fpl-archive-test-"))
        patcher = mock.patch.object(arc, "API_BASE_URL", self.fpl.base_url)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        self.fpl.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def capture(self, include_provisional: bool = False) -> tuple[Path, dict[str, Any]]:
        client = arc.PacedClient(min_interval=0.0, max_consecutive_failures=5)
        with mock.patch("sys.stdout"):
            return arc.run_capture(self.tmp, client, None, include_provisional)

    def verify(self, manifest_path: Path) -> dict[str, Any]:
        return arc.verify_run(manifest_path, self.tmp)


class FinalityTests(ArchiveTestCase):

    def test_1_current_gameweek_final_captures_summaries_as_final(self) -> None:
        self.fpl.state["events"] = make_events(3, True)
        path, manifest = self.capture()
        self.assertEqual(manifest["status"], "complete")
        self.assertEqual(manifest["captured_counts"]["element_summary"], 3)
        self.assertEqual(manifest["data_finality"], {
            "bootstrap_static": "snapshot", "fixtures": "snapshot",
            "event_live": "final", "element_summary": "final"})
        self.assertFalse(manifest["contains_provisional_data"])
        self.assertEqual(manifest["skipped"], [])
        self.assertTrue(self.verify(path)["passed"], self.verify(path)["problems"])

    def test_2_not_final_default_skips_summaries_and_records_reason(self) -> None:
        self.fpl.state["events"] = make_events(3, False)
        path, manifest = self.capture()
        self.assertEqual(manifest["status"], "complete")
        self.assertEqual(manifest["captured_counts"]["element_summary"], 0)
        self.assertEqual(manifest["expected_counts"]["element_summary"], 0)
        self.assertEqual(manifest["data_finality"]["element_summary"], "skipped")
        skip = [s for s in manifest["skipped"] if s["category"] == "element_summary"]
        self.assertEqual(len(skip), 1)
        self.assertIn("not confirmed final", skip[0]["reason"])
        self.assertEqual(skip[0]["current_gameweek"], 3)
        self.assertIs(skip[0]["data_checked"], False)
        self.assertFalse(any("element-summary" in p for p, _ in self.fpl.hits))
        self.assertTrue(self.verify(path)["passed"], self.verify(path)["problems"])

    def test_3_not_final_with_include_provisional_labels_summaries(self) -> None:
        self.fpl.state["events"] = make_events(3, False)
        path, manifest = self.capture(include_provisional=True)
        self.assertEqual(manifest["captured_counts"]["element_summary"], 3)
        self.assertEqual(manifest["data_finality"]["element_summary"], "provisional")
        self.assertTrue(manifest["include_provisional"])
        self.assertTrue(manifest["contains_provisional_data"])
        self.assertIn("element_summary", manifest["provisional_categories"])
        self.assertEqual(manifest["current_gameweek"], 3)
        self.assertIs(manifest["current_gameweek_data_checked"], False)
        for entry in manifest["files"]:
            if entry["endpoint"] == "element-summary":
                self.assertEqual(entry["data_finality"], "provisional")
                sidecar = json.loads((self.tmp / entry["sidecar"]).read_text())
                self.assertEqual(sidecar["data_finality"], "provisional")
        # Nothing provisional is ever labelled final.
        finals = [e for e in manifest["files"] if e["data_finality"] == "final"]
        self.assertTrue(all(e["endpoint"] == "event-live" for e in finals))
        self.assertEqual(manifest["provisional_categories"], ["element_summary"])
        self.assertTrue(self.verify(path)["passed"], self.verify(path)["problems"])

    def test_4_finished_gameweeks_still_captured(self) -> None:
        self.fpl.state["events"] = make_events(3, False)
        _, manifest = self.capture()
        self.assertEqual(manifest["gameweeks_live_captured"], [1, 2])
        self.assertEqual([s["gameweek"] for s in manifest["gameweeks_live_skipped"]], [3])
        live = sorted(int(e["key"]) for e in manifest["files"] if e["endpoint"] == "event-live")
        self.assertEqual(live, [1, 2])
        self.assertTrue(all(e["data_finality"] == "final" for e in manifest["files"]
                            if e["endpoint"] == "event-live"))

    def test_5_not_final_still_archives_bootstrap_and_fixtures(self) -> None:
        self.fpl.state["events"] = make_events(3, False)
        _, manifest = self.capture()
        self.assertEqual(manifest["captured_counts"]["bootstrap_static"], 1)
        self.assertEqual(manifest["captured_counts"]["fixtures"], 1)
        self.assertEqual(manifest["data_finality"]["bootstrap_static"], "snapshot")
        self.assertEqual(manifest["data_finality"]["fixtures"], "snapshot")
        self.assertFalse(manifest["contains_provisional_data"])

    def test_bootstrap_and_fixtures_are_snapshot_whether_or_not_final(self) -> None:
        for checked in (True, False):
            self.fpl.state["events"] = make_events(3, checked)
            path, manifest = self.capture()
            for entry in manifest["files"]:
                if entry["endpoint"] in ("bootstrap-static", "fixtures"):
                    self.assertEqual(entry["data_finality"], "snapshot")
                    sidecar = json.loads((self.tmp / entry["sidecar"]).read_text())
                    self.assertEqual(sidecar["data_finality"], "snapshot")
                    self.assertIs(sidecar["current_gameweek_data_checked"], checked)
            self.assertTrue(self.verify(path)["passed"], self.verify(path)["problems"])

    def test_verify_rejects_wrong_label_for_category(self) -> None:
        path, manifest = self.capture()
        manifest["data_finality"]["fixtures"] = "final"
        for entry in manifest["files"]:
            if entry["endpoint"] == "fixtures":
                entry["data_finality"] = "final"
                sidecar_path = self.tmp / entry["sidecar"]
                sidecar = json.loads(sidecar_path.read_text())
                sidecar["data_finality"] = "final"
                sidecar_path.write_text(json.dumps(sidecar))
        path.write_text(json.dumps(manifest))
        problems = self.verify(path)["problems"]
        self.assertTrue(any("label 'final' not allowed for fixtures" in p for p in problems),
                        problems)

    def test_recapture_keeps_earlier_final_gameweeks(self) -> None:
        self.capture()
        _, second = self.capture()
        self.assertEqual(second["gameweeks_live_captured"], [1, 2, 3])
        self.assertEqual(len(list((self.tmp / "2026-27" / "event-live" / "1").glob("*.json.gz"))), 2)

    def test_verify_rejects_final_label_when_not_data_checked(self) -> None:
        self.fpl.state["events"] = make_events(3, False)
        path, manifest = self.capture(include_provisional=True)
        manifest["data_finality"]["element_summary"] = "final"
        path.write_text(json.dumps(manifest))
        problems = self.verify(path)["problems"]
        self.assertTrue(any("finality label mismatch" in p for p in problems), problems)


class CollisionTests(ArchiveTestCase):

    def test_two_runs_in_the_same_instant_get_unique_ids_and_paths(self) -> None:
        frozen = datetime.datetime(2026, 12, 17, 10, 0, 0, 0, tzinfo=datetime.timezone.utc)
        with mock.patch.object(arc, "utc_now", return_value=frozen):
            path_a, run_a = self.capture()
            path_b, run_b = self.capture()
        self.assertNotEqual(run_a["run_id"], run_b["run_id"])
        self.assertEqual(run_a["run_id"], "20261217T100000.000000Z")
        self.assertEqual(run_b["run_id"], "20261217T100000.000001Z")
        self.assertNotEqual(path_a, path_b)
        paths_a = {e["path"] for e in run_a["files"]} | {e["sidecar"] for e in run_a["files"]}
        paths_b = {e["path"] for e in run_b["files"]} | {e["sidecar"] for e in run_b["files"]}
        self.assertFalse(paths_a & paths_b)
        # The first run's files were not overwritten: they still match its hashes.
        self.assertTrue(self.verify(path_a)["passed"], self.verify(path_a)["problems"])
        self.assertTrue(self.verify(path_b)["passed"], self.verify(path_b)["problems"])

    def test_two_runs_in_the_same_second_have_unique_ids(self) -> None:
        _, run_a = self.capture()
        _, run_b = self.capture()
        self.assertNotEqual(run_a["run_id"], run_b["run_id"])
        self.assertRegex(run_a["run_id"], r"^\d{8}T\d{6}\.\d{6}Z$")

    def test_existing_file_is_never_overwritten(self) -> None:
        folder = self.tmp / "x"
        folder.mkdir()
        existing = folder / "20261217T100000.000000Z.json.gz"
        existing.write_bytes(b"original")
        data_path, meta_path = arc.create_unique_pair(folder, "20261217T100000.000000Z")
        self.assertEqual(existing.read_bytes(), b"original")
        self.assertEqual(data_path.name, "20261217T100000.000000Z-1.json.gz")
        self.assertEqual(meta_path.name, "20261217T100000.000000Z-1.meta.json")
        self.assertFalse((folder / "20261217T100000.000000Z.meta.json").exists())

    def test_run_id_reservation_skips_taken_ids(self) -> None:
        moment = datetime.datetime(2026, 12, 17, 10, 0, 0, 5, tzinfo=datetime.timezone.utc)
        first, _ = arc.reserve_run_id(self.tmp / "runs", moment)
        second, _ = arc.reserve_run_id(self.tmp / "runs", moment)
        self.assertEqual((first, second), ("20261217T100000.000005Z", "20261217T100000.000006Z"))

    def test_verify_accepts_old_whole_second_run_id_format(self) -> None:
        # A version 1 manifest, shaped like the first real run.
        self.capture()
        season = self.tmp / "2026-27"
        new_manifest = next((season / "runs").glob("*.json"))
        old = json.loads(new_manifest.read_text())
        for key in ("manifest_version", "data_finality", "skipped",
                    "contains_provisional_data", "provisional_categories",
                    "include_provisional"):
            old.pop(key)
        for entry in old["files"]:
            entry.pop("data_finality")
        old["run_id"] = "20261216T000000Z"
        (season / "runs" / "20261216T000000Z.json").write_text(json.dumps(old))
        found = arc.find_manifest(self.tmp, "20261216T000000Z")
        result = arc.verify_run(found, self.tmp)
        self.assertTrue(result["passed"], result["problems"])
        self.assertEqual(result["manifest_version"], 1)

    @unittest.skipUnless((EXISTING_ARCHIVE / "2026-27" / "runs" / f"{EXISTING_RUN_ID}.json").exists(),
                         "original archive not present")
    def test_original_archive_run_still_verifies(self) -> None:
        with mock.patch.object(arc, "API_BASE_URL", "https://fantasy.premierleague.com/api/"):
            result = arc.verify_run(arc.find_manifest(EXISTING_ARCHIVE, EXISTING_RUN_ID),
                                    EXISTING_ARCHIVE)
        self.assertTrue(result["passed"], result["problems"])
        self.assertEqual(result["files_verified"], 700)


class IntegrityTests(ArchiveTestCase):

    def test_raw_body_is_stored_byte_for_byte(self) -> None:
        _, manifest = self.capture()
        entry = next(e for e in manifest["files"] if e["endpoint"] == "fixtures")
        stored = gzip.decompress((self.tmp / entry["path"]).read_bytes())
        self.assertEqual(stored, self.fpl.body_for("/api/fixtures/"))
        sidecar = json.loads((self.tmp / entry["sidecar"]).read_text())
        self.assertEqual(sidecar["hash"]["algorithm"], "SHA-256")
        self.assertIn("uncompressed", sidecar["hash"]["computed_over"])
        self.assertEqual(sidecar["source_url"], self.fpl.base_url + "fixtures/")

    def test_verify_detects_hash_gzip_json_and_count_problems(self) -> None:
        path, manifest = self.capture()
        files = {e["endpoint"]: e for e in manifest["files"]}
        # Hash: valid gzip, different content.
        (self.tmp / files["fixtures"]["path"]).write_bytes(gzip.compress(b'{"changed": 1}'))
        # Gzip: not gzip at all.
        (self.tmp / files["event-live"]["path"]).write_bytes(b"not gzip")
        problems = self.verify(path)["problems"]
        self.assertTrue(any("hash mismatch" in p for p in problems), problems)
        self.assertTrue(any("gzip error" in p for p in problems), problems)
        # JSON: body that is not JSON, with a matching hash so only parsing fails.
        summary = files["element-summary"]
        bad_body = b"<html>not json</html>"
        (self.tmp / summary["path"]).write_bytes(gzip.compress(bad_body))
        sidecar_path = self.tmp / summary["sidecar"]
        sidecar = json.loads(sidecar_path.read_text())
        sidecar["hash"]["value"] = arc.sha256_hex(bad_body)
        sidecar["body_bytes"] = len(bad_body)
        sidecar_path.write_text(json.dumps(sidecar))
        manifest = json.loads(path.read_text())
        for entry in manifest["files"]:
            if entry["path"] == summary["path"]:
                entry["sha256"] = arc.sha256_hex(bad_body)
        manifest["expected_counts"]["element_summary"] = 99  # count mismatch
        path.write_text(json.dumps(manifest))
        problems = self.verify(path)["problems"]
        self.assertTrue(any("invalid JSON" in p for p in problems), problems)
        self.assertTrue(any("element_summary: expected 99" in p for p in problems), problems)

    def test_verify_flags_in_progress_placeholder(self) -> None:
        run_id, manifest_path = arc.reserve_run_id(self.tmp / "2026-27" / "runs", arc.utc_now())
        result = self.verify(manifest_path)
        self.assertFalse(result["passed"])
        self.assertEqual(result["run_status"], "in_progress")


class ClientRegressionTests(ArchiveTestCase):

    def test_retry_after_backoff_404_abort_and_pacing(self) -> None:
        base = self.fpl.base_url
        self.fpl.plan = {
            "/api/ok/": [(429, {"Retry-After": "2"})],
            "/api/svc/": [(503, {}), (503, {}), (503, {})],
        }
        client = arc.PacedClient(min_interval=1.0, max_consecutive_failures=2)
        with mock.patch("sys.stdout"):
            ok = client.get(base + "ok/")
            self.assertEqual((ok["status"], ok["attempts"]), (200, 2))
            not_found = client.get(base + "missing/")
            self.assertEqual((not_found["status"], not_found["attempts"]), (404, 1))
            self.assertEqual(client.consecutive_failures, 1)
            with self.assertRaises(arc.AbortCapture):
                client.get(base + "svc/")
        times = [t for _, t in self.fpl.hits]
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertGreaterEqual(min(gaps), 0.99, gaps)       # 1 request/second, retries too
        self.assertGreaterEqual(gaps[0], 1.99, gaps)         # Retry-After: 2
        self.assertGreaterEqual(gaps[3], 1.99, gaps)         # backoff 2s
        self.assertGreaterEqual(gaps[4], 3.99, gaps)         # backoff 4s

    def test_success_resets_consecutive_failures(self) -> None:
        client = arc.PacedClient(min_interval=0.0, max_consecutive_failures=2)
        with mock.patch("sys.stdout"):
            client.get(self.fpl.base_url + "missing/")
            client.get(self.fpl.base_url + "ok/")
            self.assertEqual(client.consecutive_failures, 0)
            client.get(self.fpl.base_url + "missing/")  # would abort if not reset

    def test_network_error_is_reported_not_raised(self) -> None:
        client = arc.PacedClient(min_interval=0.0, max_consecutive_failures=5)
        with mock.patch.object(arc, "MAX_ATTEMPTS_PER_REQUEST", 1), mock.patch("sys.stdout"):
            result = client.get("http://127.0.0.1:9/unreachable")
        self.assertIsNone(result["status"])
        self.assertTrue(result["error"])

    def test_retry_after_http_date(self) -> None:
        future = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=5)
        value = arc.PacedClient._retry_after_seconds(future.strftime("%a, %d %b %Y %H:%M:%S GMT"))
        self.assertTrue(3 <= value <= 5, value)

    def test_aborted_run_still_writes_manifest(self) -> None:
        self.fpl.plan = {"/api/bootstrap-static/": [(404, {})]}
        path, manifest = self.capture()
        self.assertEqual(manifest["status"], "aborted")
        self.assertTrue(path.exists())
        self.assertEqual(json.loads(path.read_text())["status"], "aborted")


class ProgressOutputTests(ArchiveTestCase):

    def test_progress_is_visible_while_output_is_redirected_to_a_file(self) -> None:
        self.fpl.state["players"] = [1, 2]
        self.fpl.state["summary_delay"] = 1.5
        log_path = self.tmp / "capture.log"
        runner = (
            "import sys; sys.path.insert(0, sys.argv[1]); import archive_fpl_raw as a; "
            "a.API_BASE_URL = sys.argv[2]; "
            "sys.argv = ['archive_fpl_raw.py', '--archive-dir', sys.argv[3]]; a.main()"
        )
        with open(log_path, "w") as log:
            proc = subprocess.Popen(
                [sys.executable, "-I", "-c", runner, str(REPO_ROOT / "scripts"),
                 self.fpl.base_url, str(self.tmp / "archive")],
                stdout=log, stderr=subprocess.STDOUT,
            )
            seen_while_running = False
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline and proc.poll() is None:
                if "[3/4]" in log_path.read_text():
                    seen_while_running = proc.poll() is None
                    break
                time.sleep(0.2)
            proc.wait(timeout=60)
        output = log_path.read_text()
        self.assertTrue(seen_while_running, output)
        self.assertEqual(proc.returncode, 0, output)
        self.assertIn("Verification      : PASSED", output)


if __name__ == "__main__":
    unittest.main(verbosity=2)
