#!/usr/bin/env python3
"""Notify the orchestrator pane when herdr workers leave working state."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path


NON_TERMINAL = {"working"}


def run_json(args: list[str]) -> dict:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run(args: list[str]) -> None:
    subprocess.run(args, check=True, text=True, capture_output=True)


def panes() -> list[dict]:
    return run_json(["herdr", "pane", "list"])["result"]["panes"]


def focused_pane_id() -> str:
    for pane in panes():
        if pane.get("focused"):
            return pane["pane_id"]
    raise RuntimeError("No focused herdr pane found; pass --orchestrator-pane.")


def send_message(pane_id: str, text: str) -> None:
    try:
        run(["herdr", "pane", "run", pane_id, text])
    except subprocess.CalledProcessError:
        run(["herdr", "pane", "send-text", pane_id, text])
        run(["herdr", "pane", "send-keys", pane_id, "Enter"])


def snapshot(orchestrator: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for pane in panes():
        pane_id = pane.get("pane_id")
        if not pane_id or pane_id == orchestrator:
            continue
        status = pane.get("agent_status")
        if isinstance(status, str):
            result[pane_id] = status
    return result


def collect_worker(pane_id: str, session: str, role: str, lines: int) -> str:
    script = Path(__file__).with_name("collect_worker.py")
    result = subprocess.run(
        [
            str(script),
            "--pane",
            pane_id,
            "--session",
            session,
            "--role",
            role,
            "--lines",
            str(lines),
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orchestrator-pane", help="Pane id to notify. Defaults to focused pane.")
    parser.add_argument("--interval", type=float, default=5.0, help="Polling interval in seconds.")
    parser.add_argument("--once", action="store_true", help="Exit after the first notification.")
    parser.add_argument("--archive-session", help="If set, collect changed worker panes under agent-runs/<session>.")
    parser.add_argument("--archive-lines", type=int, default=2000, help="Lines to archive per worker.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside herdr.")

    orchestrator = args.orchestrator_pane or focused_pane_id()
    previous = snapshot(orchestrator)

    while True:
        time.sleep(args.interval)
        current = snapshot(orchestrator)
        for pane_id, old_status in previous.items():
            new_status = current.get(pane_id)
            if old_status in NON_TERMINAL and new_status and new_status not in NON_TERMINAL:
                archive_note = ""
                if args.archive_session:
                    role = f"worker-{pane_id}"
                    try:
                        archive_note = " " + collect_worker(
                            pane_id,
                            args.archive_session,
                            role,
                            args.archive_lines,
                        ).splitlines()[-1]
                    except Exception as exc:
                        archive_note = f" Archive failed: {exc}"
                send_message(
                    orchestrator,
                    f"[herdr-orchestrator] worker pane {pane_id} changed from {old_status} to {new_status}.{archive_note} Please read its output and summarize.",
                )
                if args.once:
                    return 0
        previous = current


if __name__ == "__main__":
    raise SystemExit(main())
