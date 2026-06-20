from __future__ import annotations

import json
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import spawn_worker
import watch_workers


class HarnessMetadataTests(unittest.TestCase):
    def test_pane_file_record_is_small(self) -> None:
        pane_file = self._tmp_file("panes.jsonl")

        spawn_worker.append_pane_file(
            str(pane_file),
            {
                "worker": "verify-docs",
                "worker_type": "verify",
                "pane_id": "w1-2",
                "orchestrator_pane": "w1-1",
                "cwd": "/repo",
                "sandbox": "read-only",
                "approval": "never",
                "prompt_delivery": "argv",
                "expected_done_line": "DONE verify",
            },
        )

        record = json.loads(pane_file.read_text(encoding="utf-8"))
        self.assertEqual(
            set(record),
            {
                "worker",
                "worker_type",
                "pane_id",
                "orchestrator_pane",
                "cwd",
                "sandbox",
                "approval",
                "prompt_delivery",
                "expected_done_line",
                "created_at",
            },
        )
        self.assertEqual(record["worker_type"], "verify")

    def test_raw_command_has_no_kimi_special_case(self) -> None:
        args = SimpleNamespace(command="kimi", inject_prompt=True)

        self.assertEqual(spawn_worker.build_command(args, "ignored"), "kimi")

    def test_raw_command_appends_prompt_when_not_injecting(self) -> None:
        args = SimpleNamespace(command="kimi -p", inject_prompt=False)

        self.assertEqual(spawn_worker.build_command(args, "hello"), "kimi -p hello")

    def test_inject_prompt_submits_with_enter_key(self) -> None:
        calls = []

        def fake_run(args: list[str]):
            calls.append(args)

        args = [
            "spawn_worker.py",
            "--name",
            "worker",
            "--command",
            "kimi",
            "--prompt",
            "hello",
            "--orchestrator-pane",
            "p1",
            "--inject-prompt",
        ]

        with patch.dict("os.environ", {"HERDR_ENV": "1"}), patch("sys.argv", args), patch.object(
            spawn_worker, "pane_exists", return_value=True, create=True
        ), patch.object(spawn_worker, "load_layout", return_value={}, create=True), patch.object(
            spawn_worker, "save_layout", create=True
        ), patch.object(spawn_worker.time, "sleep", lambda _delay: None), patch.object(
            spawn_worker, "split_pane", return_value="p2"
        ), patch.object(
            spawn_worker, "run", fake_run
        ), patch(
            "sys.stdout", StringIO()
        ):
            self.assertEqual(spawn_worker.main(), 0)

        self.assertIn(["herdr", "pane", "send-keys", "p2", "Enter"], calls)

    def test_pane_list_parser_accepts_supported_json_shapes(self) -> None:
        envelope = watch_workers.parse_pane_list('{"result":{"panes":[{"pane_id":"w1-1"}]}}')
        top_level = watch_workers.parse_pane_list('{"panes":[{"pane_id":"w1-2"}]}')
        plain_list = watch_workers.parse_pane_list('[{"pane_id":"w1-3"}]')

        self.assertEqual(envelope, [{"pane_id": "w1-1"}])
        self.assertEqual(top_level, [{"pane_id": "w1-2"}])
        self.assertEqual(plain_list, [{"pane_id": "w1-3"}])

    def test_pane_list_parser_errors_when_panes_missing(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "panes array"):
            watch_workers.parse_pane_list('{"result":{}}')

    def test_load_watch_set_uses_explicit_panes_and_pane_file(self) -> None:
        pane_file = self._tmp_file("panes.jsonl")
        pane_file.write_text('{"pane_id":"w1-2","worker":"plan"}\n', encoding="utf-8")
        args = SimpleNamespace(pane=["w1-1"], pane_file=str(pane_file))

        pane_ids, metadata = watch_workers.load_watch_set(args)

        self.assertEqual(pane_ids, ["w1-1", "w1-2"])
        self.assertEqual(metadata["w1-2"]["worker"], "plan")

    def test_append_event_writes_jsonl(self) -> None:
        event_log = self._tmp_file("events.jsonl")

        watch_workers.append_event(str(event_log), {"event": "worker_done", "pane_id": "p1"})

        event = json.loads(event_log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(event["event"], "worker_done")
        self.assertEqual(event["pane_id"], "p1")
        self.assertIn("timestamp", event)

    def test_print_done_reminds_to_close_completed_pane(self) -> None:
        output = StringIO()

        with patch("sys.stdout", output):
            watch_workers.print_done({"event": "worker_done", "pane_id": "p1"})

        lines = output.getvalue().splitlines()
        self.assertEqual(json.loads(lines[0])["pane_id"], "p1")
        self.assertEqual(lines[1], watch_workers.REMINDER)

    def test_wait_any_returns_on_first_working_to_terminal_transition(self) -> None:
        snapshots = [
            {"p1": "working", "p2": "working"},
            {"p1": "working", "p2": "idle"},
            {"p1": "idle", "p2": "idle"},
        ]
        output = StringIO()

        def fake_statuses() -> dict[str, str]:
            return snapshots.pop(0)

        with patch.object(watch_workers, "statuses", fake_statuses), patch.object(
            watch_workers.time, "sleep", lambda _interval: None
        ), patch("sys.stdout", output):
            watch_workers.wait_any(["p1", "p2"], {"p2": {"worker": "verify", "worker_type": "verify"}}, 0.01, None)

        event = json.loads(output.getvalue().splitlines()[0])
        self.assertEqual(event["pane_id"], "p2")
        self.assertEqual(event["old_status"], "working")
        self.assertEqual(event["status"], "idle")

    def test_wait_any_waits_for_initial_idle_to_work_then_done(self) -> None:
        snapshots = [
            {"p1": "idle", "p2": "working"},
            {"p1": "working", "p2": "working"},
            {"p1": "done", "p2": "working"},
        ]
        output = StringIO()

        def fake_statuses() -> dict[str, str]:
            return snapshots.pop(0)

        with patch.object(watch_workers, "statuses", fake_statuses), patch.object(
            watch_workers.time, "sleep", lambda _interval: None
        ), patch("sys.stdout", output):
            watch_workers.wait_any(["p1", "p2"], {}, 0.01, None)

        event = json.loads(output.getvalue().splitlines()[0])
        self.assertEqual(event["pane_id"], "p1")
        self.assertEqual(event["old_status"], "working")
        self.assertEqual(event["status"], "done")

    def test_wait_any_ignores_initial_done_until_seen_working(self) -> None:
        snapshots = [
            {"p1": "done", "p2": "working"},
            {"p1": "done", "p2": "working"},
            {"p1": "working", "p2": "working"},
            {"p1": "done", "p2": "working"},
        ]
        output = StringIO()

        def fake_statuses() -> dict[str, str]:
            return snapshots.pop(0)

        with patch.object(watch_workers, "statuses", fake_statuses), patch.object(
            watch_workers.time, "sleep", lambda _interval: None
        ), patch("sys.stdout", output):
            watch_workers.wait_any(["p1", "p2"], {}, 0.01, None)

        event = json.loads(output.getvalue().splitlines()[0])
        self.assertEqual(event["pane_id"], "p1")
        self.assertEqual(event["old_status"], "working")
        self.assertEqual(event["status"], "done")

    def test_wait_any_waits_for_initial_missing_to_work_then_missing(self) -> None:
        snapshots = [
            {"p2": "working"},
            {"p1": "working", "p2": "working"},
            {"p2": "working"},
        ]
        output = StringIO()

        def fake_statuses() -> dict[str, str]:
            return snapshots.pop(0)

        with patch.object(watch_workers, "statuses", fake_statuses), patch.object(
            watch_workers.time, "sleep", lambda _interval: None
        ), patch("sys.stdout", output):
            watch_workers.wait_any(["p1", "p2"], {}, 0.01, None)

        event = json.loads(output.getvalue().splitlines()[0])
        self.assertEqual(event["pane_id"], "p1")
        self.assertEqual(event["old_status"], "working")
        self.assertEqual(event["status"], "missing")

    def _tmp_file(self, name: str) -> Path:
        return Path(tempfile.mkdtemp(prefix="herdr-orchestrator-tests-")) / name


if __name__ == "__main__":
    unittest.main()
