#!/usr/bin/env python3
"""Notify when herdr workers leave working state."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


NON_TERMINAL = {"working"}
TERMINAL_STATUSES = ("idle", "blocked", "done", "unknown")


def run_json(args: list[str]) -> dict:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run(args: list[str]) -> None:
    subprocess.run(args, check=True, text=True, capture_output=True)


def panes() -> list[dict]:
    return run_json(["herdr", "pane", "list"])["result"]["panes"]


def panes_from_file(path: str) -> list[str]:
    pane_ids: list[str] = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid JSON in pane file {path}:{line_number}: {exc}") from exc
        pane_id = record.get("pane_id")
        if not isinstance(pane_id, str) or not pane_id:
            raise RuntimeError(f"Missing pane_id in pane file {path}:{line_number}")
        pane_ids.append(pane_id)
    return pane_ids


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


def pane_status(pane_id: str) -> str | None:
    for pane in panes():
        if pane.get("pane_id") == pane_id:
            status = pane.get("agent_status")
            return status if isinstance(status, str) else None
    return None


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


def archive_note(args: argparse.Namespace, pane_id: str) -> str:
    if not args.archive_session:
        return ""
    role = f"worker-{pane_id}"
    try:
        collected = collect_worker(
            pane_id,
            args.archive_session,
            role,
            args.archive_lines,
        ).splitlines()
        return f" {collected[-1]}" if collected else ""
    except Exception as exc:
        return f" Archive failed: {exc}"


def notify(args: argparse.Namespace, orchestrator: str, pane_id: str, old_status: str, new_status: str) -> None:
    message = f"[herdr] {pane_id}: {old_status}->{new_status}.{archive_note(args, pane_id)} Read output."
    if args.notify_mode == "stdout":
        print(message, flush=True)
    elif args.notify_mode == "pane":
        send_message(orchestrator, message)


def wait_for_status(pane_id: str, status: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        ["herdr", "wait", "agent-status", pane_id, "--status", status],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def wait_until_any_not_working(pane_ids: list[str], poll_interval: float) -> tuple[str, str]:
    for pane_id in pane_ids:
        initial = pane_status(pane_id)
        if initial and initial not in NON_TERMINAL:
            return pane_id, initial

    waits = {
        (pane_id, status): wait_for_status(pane_id, status)
        for pane_id in pane_ids
        for status in TERMINAL_STATUSES
    }
    try:
        while True:
            active_waits = 0
            for (pane_id, status), process in waits.items():
                code = process.poll()
                if code is None:
                    active_waits += 1
                if code == 0:
                    return pane_id, status
                if code not in (None, 0):
                    status_now = pane_status(pane_id)
                    if status_now and status_now not in NON_TERMINAL:
                        return pane_id, status_now
            if active_waits == 0:
                return poll_until_any_not_working(pane_ids, poll_interval)
            time.sleep(poll_interval)
    finally:
        for process in waits.values():
            if process.poll() is None:
                process.terminate()


def poll_until_any_not_working(pane_ids: list[str], poll_interval: float) -> tuple[str, str]:
    wanted = set(pane_ids)
    while True:
        for pane_id, status in snapshot("").items():
            if pane_id in wanted and status not in NON_TERMINAL:
                return pane_id, status
        time.sleep(poll_interval)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orchestrator-pane", help="Pane id to notify. Defaults to focused pane.")
    parser.add_argument("--pane", action="append", default=[], help="Worker pane id to watch. Repeatable. If omitted, all non-orchestrator panes are discovered by polling.")
    parser.add_argument("--pane-file", help="JSONL file written by spawn_worker.py --pane-file. Adds each recorded pane_id to the watch set.")
    parser.add_argument("--interval", type=float, default=5.0, help="Polling interval in seconds.")
    parser.add_argument("--use-herdr-wait", action="store_true", help="For explicit --pane values, block on `herdr wait agent-status` instead of polling pane list.")
    parser.add_argument("--notify-mode", choices=("pane", "stdout", "none"), default="pane", help="Notification target. Default: pane.")
    parser.add_argument("--once", action="store_true", help="Exit after the first notification.")
    parser.add_argument("--archive-session", help="If set, collect changed worker panes under agent-runs/<session>.")
    parser.add_argument("--archive-lines", type=int, default=2000, help="Lines to archive per worker.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside herdr.")

    orchestrator = args.orchestrator_pane or focused_pane_id()
    if args.pane_file:
        args.pane.extend(panes_from_file(args.pane_file))
        args.pane = list(dict.fromkeys(args.pane))

    if args.use_herdr_wait and not args.pane:
        parser.error("--use-herdr-wait requires at least one --pane")

    if args.use_herdr_wait:
        remaining = list(dict.fromkeys(args.pane))
        while remaining:
            pane_id, new_status = wait_until_any_not_working(remaining, min(args.interval, 1.0))
            notify(args, orchestrator, pane_id, "working", new_status)
            if args.once:
                return 0
            remaining = [candidate for candidate in remaining if candidate != pane_id]
        return 0

    previous = snapshot(orchestrator)
    wanted = set(args.pane)
    if args.pane:
        previous = {pane_id: status for pane_id, status in previous.items() if pane_id in wanted}

    while True:
        time.sleep(args.interval)
        current = snapshot(orchestrator)
        if args.pane:
            current = {pane_id: status for pane_id, status in current.items() if pane_id in wanted}
        for pane_id, old_status in previous.items():
            new_status = current.get(pane_id)
            if old_status in NON_TERMINAL and new_status and new_status not in NON_TERMINAL:
                notify(args, orchestrator, pane_id, old_status, new_status)
                if args.once:
                    return 0
        previous = current


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"watch_workers.py: {exc}", file=sys.stderr)
        raise SystemExit(1)
