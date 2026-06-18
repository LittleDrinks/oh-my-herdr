from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import progress


class ProgressTests(unittest.TestCase):
    def test_accepts_plan_to_implement(self) -> None:
        handoff = self._handoff()

        result = progress.validate_transition("plan", "implement", handoff)

        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["current"], "plan")
        self.assertEqual(result["next_worker_type"], "implement")
        self.assertEqual(result["handoff_path"], str(handoff))
        self.assertEqual(result["max_verify_concurrency"], 3)

    def test_rejects_invalid_transition(self) -> None:
        handoff = self._handoff()

        with self.assertRaisesRegex(progress.ProgressError, "invalid transition verify -> implement"):
            progress.validate_transition("verify", "implement", handoff)

    def test_rejects_missing_handoff(self) -> None:
        missing = Path(tempfile.mkdtemp(prefix="progress-test-")) / "missing.md"

        with self.assertRaisesRegex(progress.ProgressError, "handoff file does not exist"):
            progress.validate_transition("plan", "implement", missing)

    def test_accepts_verify_to_plan(self) -> None:
        result = progress.validate_transition("verify", "plan", self._handoff())

        self.assertEqual(result["status"], "accepted")

    def test_accepts_pr_to_plan(self) -> None:
        result = progress.validate_transition("pr", "plan", self._handoff())

        self.assertEqual(result["status"], "accepted")

    def test_accepts_pr_to_ready_for_human_review(self) -> None:
        result = progress.validate_transition("pr", "ready_for_human_review", self._handoff())

        self.assertEqual(result["status"], "accepted")

    def test_cli_exits_nonzero_for_invalid_transition(self) -> None:
        handoff = self._handoff()

        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "progress.py"),
                "--current",
                "verify",
                "--next",
                "implement",
                "--handoff",
                str(handoff),
            ],
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn('"status": "blocked"', result.stdout)

    def _handoff(self) -> Path:
        path = Path(tempfile.mkdtemp(prefix="progress-test-")) / "handoff.md"
        path.write_text("handoff\n", encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
