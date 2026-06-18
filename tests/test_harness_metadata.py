from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import collect_worker
import herdr_cli
import spawn_worker
import watch_workers


class HarnessMetadataTests(unittest.TestCase):
    def test_completion_accepts_expected_done_line_anywhere_in_transcript(self) -> None:
        text = "Actual report\nDONE verifier\n\nCodex UI status line\n"

        result = collect_worker.completion_result(text, "DONE verifier")

        self.assertTrue(result["done_line_seen"])
        self.assertEqual(result["completion_status"], "complete")
        self.assertEqual(result["completion_kind"], "expected_done_line")
        self.assertEqual(result["observed_final_line"], "Codex UI status line")

    def test_collector_reports_complete_when_done_precedes_trailing_tui_text(self) -> None:
        run_cwd = Path(tempfile.mkdtemp(prefix="herdr-orchestrator-collect-"))
        captured = "Actual report\nDONE verifier\n\nCodex TUI trailing status\n"

        def fake_pane_info(pane_id: str) -> dict:
            self.assertEqual(pane_id, "pane:1")
            return {"pane_id": pane_id, "agent_status": "idle"}

        def fake_pane_read(pane_id: str, source: str, lines: int, ansi: bool = False) -> str:
            self.assertEqual(pane_id, "pane:1")
            self.assertEqual(lines, 2000)
            return "\x1b[32m" + captured if ansi else captured

        argv = [
            "collect_worker.py",
            "--pane",
            "pane:1",
            "--session",
            "run",
            "--role",
            "verifier",
            "--expected-done-line",
            "DONE verifier",
            "--no-postflight-git",
        ]

        previous_cwd = Path.cwd()
        with patch.object(collect_worker, "pane_info", fake_pane_info), patch.object(
            collect_worker, "pane_read", fake_pane_read
        ), patch.object(sys, "argv", argv), patch.object(collect_worker.subprocess, "run") as fake_run:
            fake_run.return_value = subprocess.CompletedProcess([], 0, stdout="")
            try:
                os.chdir(run_cwd)
                self.assertEqual(collect_worker.main(), 0)
            finally:
                os.chdir(previous_cwd)

        result_files = list((run_cwd / "agent-runs" / "run").glob("*.result.json"))
        self.assertEqual(len(result_files), 1)
        result = json.loads(result_files[0].read_text(encoding="utf-8"))

        self.assertTrue(result["done_line_seen"])
        self.assertEqual(result["completion_status"], "complete")
        self.assertEqual(result["completion_kind"], "expected_done_line")
        self.assertEqual(result["observed_final_line"], "Codex TUI trailing status")

    def test_completion_requires_standalone_expected_done_line(self) -> None:
        text = "Required final line: DONE verifier\n\nActual report\nDONE other\n"

        result = collect_worker.completion_result(text, "DONE verifier")

        self.assertFalse(result["done_line_seen"])
        self.assertEqual(result["completion_status"], "incomplete")
        self.assertEqual(result["completion_kind"], "missing_expected_done_line")
        self.assertEqual(result["observed_final_line"], "DONE other")

    def test_completion_accepts_terminal_wrapped_done_line(self) -> None:
        text = "Report\nDONE progress-smoke-\n  plan\n"

        result = collect_worker.completion_result(text, "DONE progress-smoke-plan")

        self.assertTrue(result["done_line_seen"])
        self.assertEqual(result["completion_status"], "complete")

    def test_completion_does_not_accept_done_substring_in_instruction(self) -> None:
        text = "Finish with exactly: DONE progress-smoke-\n  plan\nActual report\n"

        result = collect_worker.completion_result(text, "DONE progress-smoke-plan")

        self.assertFalse(result["done_line_seen"])
        self.assertEqual(result["completion_status"], "incomplete")

    def test_snapshot_completion_is_not_final(self) -> None:
        text = "Progress report\nstill running\n"

        result = collect_worker.completion_result(text, "DONE verifier", "snapshot")

        self.assertFalse(result["done_line_seen"])
        self.assertEqual(result["completion_status"], "not_final")
        self.assertEqual(result["completion_kind"], "snapshot")

    def test_artifact_prefix_includes_pane_id_and_high_resolution_stamp(self) -> None:
        run_dir = Path("/tmp/run")

        with patch.object(collect_worker.time, "strftime", return_value="20260617-120000"), patch.object(
            collect_worker.time, "time_ns", side_effect=[100, 101]
        ):
            first = collect_worker.artifact_prefix(run_dir, "pane:1")
            second = collect_worker.artifact_prefix(run_dir, "pane:2")

        self.assertEqual(first.name, "collect-20260617-120000-100-pane-1")
        self.assertEqual(second.name, "collect-20260617-120000-101-pane-2")
        self.assertNotEqual(first, second)

    def test_git_postflight_flags_changes_outside_allowed_paths(self) -> None:
        def fake_run(args: list[str], check: bool, text: bool, capture_output: bool) -> subprocess.CompletedProcess[str]:
            self.assertTrue(check)
            self.assertTrue(text)
            self.assertTrue(capture_output)
            if "--short" in args:
                return subprocess.CompletedProcess(args, 0, stdout=" M scripts/collect_worker.py\n M README.md\n")
            return subprocess.CompletedProcess(args, 0, stdout=" M scripts/collect_worker.py\0 M README.md\0")

        with patch.object(collect_worker.subprocess, "run", fake_run):
            result = collect_worker.git_postflight(".", ["scripts/*.py"])

        self.assertTrue(result["available"])
        self.assertTrue(result["dirty"])
        self.assertEqual(result["changed_files"], ["scripts/collect_worker.py", "README.md"])
        self.assertEqual(result["outside_allowed_paths"], ["README.md"])
        self.assertEqual(result["scope_status"], "outside_allowed_paths")

    def test_git_postflight_reports_unavailable_without_worktree(self) -> None:
        result = collect_worker.git_postflight(None, ["scripts/*.py"])

        self.assertFalse(result["available"])
        self.assertIsNone(result["dirty"])
        self.assertIsNone(result["worktree"])
        self.assertEqual(result["scope_status"], "unavailable")
        self.assertIn("worker cwd unavailable", result["error"])

    def test_handoff_metadata_reads_compact_fields_only(self) -> None:
        handoff = self._tmp_file("handoff.yaml")
        handoff.write_text(
            "next_worker_type: verify\nstatus: pass\nsummary: one sentence\nlarge_body: ignored\n",
            encoding="utf-8",
        )

        result = collect_worker.handoff_metadata(str(handoff))

        self.assertTrue(result["exists"])
        self.assertTrue(result["is_file"])
        self.assertEqual(result["next_worker_type"], "verify")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["summary"], "one sentence")
        self.assertNotIn("large_body", result)

    def test_watcher_archive_uses_pane_metadata_cwd(self) -> None:
        args = SimpleNamespace(
            archive_session="run",
            no_archive=False,
            archive_lines=2000,
            collection_kind="final",
            expected_done_line=None,
            worktree=None,
            no_postflight_git=False,
            allowed_path=[],
            handoff_path=None,
        )
        calls = []

        def fake_collect_worker(*call_args: object) -> str:
            calls.append(call_args)
            return "Collected pane: p1\nCompletion status: complete (expected_done_line)"

        with patch.object(watch_workers, "collect_worker", fake_collect_worker):
            note = watch_workers.archive_note(
                args,
                "p1",
                {
                    "p1": {
                        "worker": "verifier",
                        "cwd": "/worker/repo",
                        "expected_done_line": "DONE verifier",
                    }
                },
            )

        self.assertIn("Completion status: complete", note)
        self.assertEqual(calls[0][2], "verifier")
        self.assertEqual(calls[0][5], "DONE verifier")
        self.assertEqual(calls[0][6], "/worker/repo")
        self.assertIsNone(calls[0][9])

    def test_archive_note_skips_collector_when_no_archive(self) -> None:
        args = SimpleNamespace(
            archive_session="run",
            no_archive=True,
            progress=False,
        )

        with patch.object(watch_workers, "collect_worker") as fake_collect:
            note = watch_workers.archive_note(args, "p1", {}, "/tmp/events.jsonl")

        self.assertEqual(note, "")
        fake_collect.assert_not_called()

    def test_spawn_infers_read_only_sandbox_from_template_role(self) -> None:
        args = SimpleNamespace(name="smoke-worker", var=["role=reviewer"])

        role = spawn_worker.infer_role(args, spawn_worker.vars_dict(args))

        self.assertEqual(role, "reviewer")
        self.assertEqual(spawn_worker.default_sandbox_for_role(role), "read-only")

    def test_pane_file_record_includes_completion_metadata(self) -> None:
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
                "prompt_delivery": "initial-argument",
                "expected_done_line": "DONE verifier",
                "next_worker_type": "ci",
                "handoff_path": "/tmp/verify.md",
            },
        )

        record = json.loads(pane_file.read_text(encoding="utf-8"))

        self.assertEqual(record["expected_done_line"], "DONE verifier")
        self.assertEqual(record["worker_type"], "verify")
        self.assertEqual(record["next_worker_type"], "ci")
        self.assertEqual(record["handoff_path"], "/tmp/verify.md")
        self.assertEqual(record["sandbox"], "read-only")
        self.assertEqual(record["cwd"], "/repo")

    def test_progress_note_uses_pane_metadata(self) -> None:
        args = SimpleNamespace(
            progress=True,
            current_worker_type=None,
            next_worker_type=None,
            handoff_path=None,
            machine=None,
        )
        with patch.object(
            watch_workers,
            "progress_check",
            return_value={
                "status": "accepted",
                "current": "plan",
                "next_worker_type": "implement",
                "handoff_path": "/tmp/handoff.md",
                "exit_code": 0,
            },
        ) as fake_progress:
            note = watch_workers.progress_note(
                args,
                "p1",
                {
                    "p1": {
                        "worker_type": "plan",
                        "next_worker_type": "implement",
                        "handoff_path": "/tmp/handoff.md",
                    }
                },
            )

        self.assertIn("Progress accepted: plan->implement", note)
        fake_progress.assert_called_once_with("plan", "implement", "/tmp/handoff.md", None, None, "p1")

    def test_progress_note_allows_next_from_handoff(self) -> None:
        args = SimpleNamespace(
            progress=True,
            current_worker_type=None,
            next_worker_type=None,
            handoff_path=None,
            machine=None,
        )
        with patch.object(
            watch_workers,
            "progress_check",
            return_value={
                "status": "accepted",
                "current": "plan",
                "next_worker_type": "implement",
                "handoff_path": "/tmp/handoff.yaml",
                "exit_code": 0,
            },
        ) as fake_progress:
            note = watch_workers.progress_note(
                args,
                "p1",
                {
                    "p1": {
                        "worker_type": "plan",
                        "handoff_path": "/tmp/handoff.yaml",
                    }
                },
            )

        self.assertIn("Progress accepted: plan->implement", note)
        fake_progress.assert_called_once_with("plan", None, "/tmp/handoff.yaml", None, None, "p1")

    def test_collector_result_path_extracts_result_metadata_line(self) -> None:
        result = watch_workers.collector_result_path(
            [
                "Collected pane: p1",
                "Run metadata: agent-runs/run/a.run.json",
                "Result metadata: agent-runs/run/a.result.json",
            ]
        )

        self.assertEqual(result, "agent-runs/run/a.result.json")

    def test_progress_note_blocks_when_missing_handoff(self) -> None:
        args = SimpleNamespace(
            progress=True,
            current_worker_type="plan",
            next_worker_type="implement",
            handoff_path=None,
            machine=None,
        )

        note = watch_workers.progress_note(args, "p1", {})

        self.assertIn("Progress blocked: missing handoff path", note)

    def test_append_event_writes_jsonl(self) -> None:
        event_log = self._tmp_file("events.jsonl")

        watch_workers.append_event(str(event_log), {"event": "worker_status", "pane_id": "p1"})

        event = json.loads(event_log.read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(event["event"], "worker_status")
        self.assertEqual(event["pane_id"], "p1")
        self.assertIn("timestamp", event)

    def test_equal_stack_ratio_yields_thirds_then_halves(self) -> None:
        self.assertAlmostEqual(spawn_worker.equal_stack_ratio(total=3, existing_workers=1), 1 / 3)
        self.assertAlmostEqual(spawn_worker.equal_stack_ratio(total=3, existing_workers=2), 1 / 2)

    def test_equal_stack_ratio_rejects_finished_batch(self) -> None:
        with self.assertRaises(ValueError):
            spawn_worker.equal_stack_ratio(total=3, existing_workers=3)

    def test_remove_worker_from_layout_deletes_empty_layout(self) -> None:
        orchestrator = "test-orchestrator"
        with patch.object(spawn_worker, "STATE_DIR", Path(tempfile.mkdtemp(prefix="layout-state-"))):
            spawn_worker.save_layout(
                orchestrator,
                {
                    "right_column_anchor": "p2",
                    "last_worker": "p2",
                    "workers": ["p2"],
                },
            )

            spawn_worker.remove_worker_from_layout(orchestrator, "p2")

            self.assertFalse(spawn_worker.state_path(orchestrator).exists())

    def test_remove_worker_from_layout_updates_last_worker(self) -> None:
        orchestrator = "test-orchestrator"
        with patch.object(spawn_worker, "STATE_DIR", Path(tempfile.mkdtemp(prefix="layout-state-"))):
            spawn_worker.save_layout(
                orchestrator,
                {
                    "right_column_anchor": "p2",
                    "last_worker": "p3",
                    "workers": ["p2", "p3"],
                },
            )

            spawn_worker.remove_worker_from_layout(orchestrator, "p3")

            layout = json.loads(spawn_worker.state_path(orchestrator).read_text(encoding="utf-8"))
            self.assertEqual(layout["workers"], ["p2"])
            self.assertEqual(layout["last_worker"], "p2")

    def test_close_panes_after_batch_closes_descending_ids(self) -> None:
        closed = []

        def fake_run(args: list[str]) -> None:
            closed.append(args[-1])

        with patch.object(watch_workers, "run", fake_run):
            result = watch_workers.close_panes_after_batch(["w1-2", "w1-4", "w1-3"])

        self.assertEqual(closed, ["w1-4", "w1-3", "w1-2"])
        self.assertEqual(result, ["w1-4", "w1-3", "w1-2"])

    def test_pane_list_uses_no_json_flag(self) -> None:
        calls = []

        def fake_run(args: list[str], check: bool, text: bool, capture_output: bool) -> subprocess.CompletedProcess[str]:
            calls.append(args)
            self.assertTrue(check)
            self.assertTrue(text)
            self.assertTrue(capture_output)
            return subprocess.CompletedProcess(
                args,
                0,
                stdout=json.dumps({"result": {"panes": [{"pane_id": "w1-1"}]}}),
            )

        with patch.object(herdr_cli.subprocess, "run", fake_run):
            panes = herdr_cli.pane_list()

        self.assertEqual(calls, [["herdr", "pane", "list"]])
        self.assertEqual(panes, [{"pane_id": "w1-1"}])

    def test_pane_list_parser_accepts_supported_json_shapes(self) -> None:
        envelope = herdr_cli.parse_pane_list_output('{"result":{"panes":[{"pane_id":"w1-1"}]}}')
        top_level = herdr_cli.parse_pane_list_output('{"panes":[{"pane_id":"w1-2"}]}')
        plain_list = herdr_cli.parse_pane_list_output('[{"pane_id":"w1-3"}]')

        self.assertEqual(envelope, [{"pane_id": "w1-1"}])
        self.assertEqual(top_level, [{"pane_id": "w1-2"}])
        self.assertEqual(plain_list, [{"pane_id": "w1-3"}])

    def test_pane_list_parser_errors_when_panes_missing(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "panes array"):
            herdr_cli.parse_pane_list_output('{"result":{}}')

    def _tmp_file(self, name: str) -> Path:
        return Path(tempfile.mkdtemp(prefix="herdr-orchestrator-tests-")) / name


if __name__ == "__main__":
    unittest.main()
