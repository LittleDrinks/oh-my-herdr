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

from herdr_cli import pane_list


NON_TERMINAL = {"working"}
TERMINAL_STATUSES = ("idle", "blocked", "done", "unknown")


def run_json(args: list[str]) -> dict:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run(args: list[str]) -> None:
    subprocess.run(args, check=True, text=True, capture_output=True)


def panes() -> list[dict]:
    return pane_list()


def pane_records_from_file(path: str) -> list[dict]:
    records: list[dict] = []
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
        records.append(record)
    return records


def panes_from_file(path: str) -> list[str]:
    return [record["pane_id"] for record in pane_records_from_file(path)]


def event_log_default(session: str | None) -> Path | None:
    if not session:
        return None
    return Path("/tmp/herdr-orchestrator") / session / "events.jsonl"


def append_event(path: str | None, payload: dict) -> None:
    if not path:
        return
    event_path = Path(path)
    event_path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        **payload,
    }
    with event_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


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


def collect_worker(
    pane_id: str,
    session: str,
    role: str,
    lines: int,
    collection_kind: str,
    expected_done_line: str | None,
    worktree: str | None,
    no_postflight_git: bool,
    allowed_paths: list[str],
    handoff_path: str | None,
) -> str:
    script = Path(__file__).with_name("collect_worker.py")
    command = [
        str(script),
        "--pane",
        pane_id,
        "--session",
        session,
        "--role",
        role,
        "--lines",
        str(lines),
        "--collection-kind",
        collection_kind,
    ]
    if worktree:
        command.extend(["--worktree", worktree])
    if expected_done_line:
        command.extend(["--expected-done-line", expected_done_line])
    if no_postflight_git:
        command.append("--no-postflight-git")
    if handoff_path:
        command.extend(["--handoff-path", handoff_path])
    for allowed_path in allowed_paths:
        command.extend(["--allowed-path", allowed_path])
    result = subprocess.run(
        command,
        check=True,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip()


def collector_result_path(lines: list[str]) -> str | None:
    prefix = "Result metadata: "
    for line in lines:
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return None


def progress_check(
    current: str,
    next_worker_type: str | None,
    handoff_path: str,
    machine: str | None,
    event_log: str | None,
    pane_id: str | None,
) -> dict:
    script = Path(__file__).with_name("progress.py")
    command = [
        sys.executable,
        str(script),
        "--current",
        current,
        "--handoff",
        handoff_path,
    ]
    if next_worker_type:
        command.extend(["--next", next_worker_type])
    if machine:
        command.extend(["--machine", machine])
    if event_log:
        command.extend(["--event-log", event_log])
    if pane_id:
        command.extend(["--pane-id", pane_id])
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        payload = {
            "status": "blocked",
            "current": current,
            "next_worker_type": next_worker_type,
            "handoff_path": handoff_path,
            "reason": result.stderr.strip() or result.stdout.strip() or "progress.py produced invalid JSON",
        }
    payload["exit_code"] = result.returncode
    return payload


def progress_note(args: argparse.Namespace, pane_id: str, pane_metadata: dict[str, dict], event_log: str | None = None) -> str:
    if not getattr(args, "progress", False):
        return ""
    metadata = pane_metadata.get(pane_id, {})
    current = getattr(args, "current_worker_type", None)
    if not current and isinstance(metadata.get("worker_type"), str):
        current = metadata["worker_type"]
    next_worker_type = getattr(args, "next_worker_type", None)
    handoff_path = getattr(args, "handoff_path", None)
    if not next_worker_type and isinstance(metadata.get("next_worker_type"), str):
        next_worker_type = metadata["next_worker_type"]
    if not handoff_path and isinstance(metadata.get("handoff_path"), str):
        handoff_path = metadata["handoff_path"]
    missing = []
    if not current:
        missing.append("current worker type")
    if not handoff_path:
        missing.append("handoff path")
    if missing:
        reason = f"missing {', '.join(missing)}"
        append_event(
            event_log,
            {
                "event": "progress",
                "status": "blocked",
                "pane_id": pane_id,
                "current": current,
                "next_worker_type": next_worker_type,
                "handoff_path": handoff_path,
                "reason": reason,
            },
        )
        return f" Progress blocked: {reason}."
    payload = progress_check(current, next_worker_type, handoff_path, getattr(args, "machine", None), event_log, pane_id)
    status = payload.get("status", "blocked")
    resolved_next = payload.get("next_worker_type") or next_worker_type
    if status == "accepted":
        return f" Progress accepted: {current}->{resolved_next} via {handoff_path}."
    reason = payload.get("reason") or "unknown reason"
    return f" Progress blocked: {current}->{resolved_next}: {reason}."


def pane_sort_key(pane_id: str) -> tuple[str, int, str]:
    prefix, sep, suffix = pane_id.rpartition("-")
    if sep and suffix.isdigit():
        return (prefix, int(suffix), pane_id)
    return (pane_id, -1, pane_id)


def close_panes_after_batch(pane_ids: list[str]) -> list[str]:
    closed: list[str] = []
    for pane_id in sorted(dict.fromkeys(pane_ids), key=pane_sort_key, reverse=True):
        try:
            run(["herdr", "pane", "close", pane_id])
            closed.append(pane_id)
        except subprocess.CalledProcessError:
            continue
    return closed


def archive_note(args: argparse.Namespace, pane_id: str, pane_metadata: dict[str, dict], event_log: str | None = None) -> str:
    if args.no_archive or not args.archive_session:
        return progress_note(args, pane_id, pane_metadata, event_log)
    metadata = pane_metadata.get(pane_id, {})
    role = metadata.get("worker") if isinstance(metadata.get("worker"), str) else f"worker-{pane_id}"
    expected_done_line = args.expected_done_line
    if not expected_done_line and isinstance(metadata.get("expected_done_line"), str):
        expected_done_line = metadata["expected_done_line"]
    metadata_cwd = metadata.get("cwd")
    worktree = args.worktree or (metadata_cwd if isinstance(metadata_cwd, str) and metadata_cwd else None)
    handoff_path = args.handoff_path or (metadata.get("handoff_path") if isinstance(metadata.get("handoff_path"), str) else None)
    try:
        collected = collect_worker(
            pane_id,
            args.archive_session,
            role,
            args.archive_lines,
            args.collection_kind,
            expected_done_line,
            worktree,
            args.no_postflight_git,
            args.allowed_path,
            handoff_path,
        ).splitlines()
        archive = f" {collected[-1]}" if collected else ""
        result_path = collector_result_path(collected)
        append_event(
            event_log,
            {
                "event": "archive",
                "status": "collected",
                "pane_id": pane_id,
                "role": role,
                "session": args.archive_session,
                "summary": collected[-1] if collected else "",
                "result_json": result_path,
            },
        )
        return archive + progress_note(args, pane_id, pane_metadata, event_log)
    except Exception as exc:
        append_event(
            event_log,
            {
                "event": "archive",
                "status": "failed",
                "pane_id": pane_id,
                "role": role,
                "session": args.archive_session,
                "reason": str(exc),
            },
        )
        return f" Archive failed: {exc}" + progress_note(args, pane_id, pane_metadata, event_log)


def notify(
    args: argparse.Namespace,
    orchestrator: str,
    pane_id: str,
    old_status: str,
    new_status: str,
    pane_metadata: dict[str, dict],
    event_log: str | None,
) -> None:
    metadata = pane_metadata.get(pane_id, {})
    append_event(
        event_log,
        {
            "event": "worker_status",
            "pane_id": pane_id,
            "worker": metadata.get("worker"),
            "worker_type": metadata.get("worker_type"),
            "old_status": old_status,
            "new_status": new_status,
        },
    )
    message = f"[herdr] {pane_id}: {old_status}->{new_status}.{archive_note(args, pane_id, pane_metadata, event_log)}"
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
    parser.add_argument("--until-all-terminal", action="store_true", help="Exit after all scoped panes have left working state. This is explicit batch-complete mode.")
    parser.add_argument("--archive-session", help="If set, collect changed worker panes under agent-runs/<session>.")
    parser.add_argument("--event-session", help="If set, write structured events to /tmp/herdr-orchestrator/<session>/events.jsonl without implying archival collection.")
    parser.add_argument("--no-archive", action="store_true", help="Do not call collect_worker.py; use handoff/progress/events only.")
    parser.add_argument("--close-after-archive", action="store_true", help="After all scoped panes are terminal and archived, close them in descending pane-id order to avoid id compaction hazards. Incompatible with --once.")
    parser.add_argument("--archive-lines", type=int, default=2000, help="Lines to archive per worker.")
    parser.add_argument("--collection-kind", choices=("final", "snapshot"), default="final", help="Artifact kind to write during archival. Default: final.")
    parser.add_argument("--expected-done-line", help="Exact standalone DONE line expected somewhere in each captured transcript unless pane-file metadata provides one.")
    parser.add_argument("--worktree", help="Git worktree for postflight dirty-state capture. Defaults to pane-file cwd metadata; unavailable when neither is set.")
    parser.add_argument("--no-postflight-git", action="store_true", help="Skip postflight git status capture during archival collection.")
    parser.add_argument("--allowed-path", action="append", default=[], help="Allowed changed path or glob for postflight scope validation. Repeatable.")
    parser.add_argument("--progress", action="store_true", help="After a worker transition, validate a proposed next step with scripts/progress.py.")
    parser.add_argument("--current-worker-type", help="Current worker type for --progress. Defaults to pane-file worker_type metadata.")
    parser.add_argument("--next-worker-type", help="Proposed next worker type for --progress. If omitted, progress.py reads next_worker_type from the handoff YAML/JSON.")
    parser.add_argument("--handoff-path", help="Worker handoff document path for --progress.")
    parser.add_argument("--machine", help="State machine YAML path for --progress. Defaults to progress.py default.")
    parser.add_argument("--event-log", help="Append structured harness events to this JSONL file. Defaults to /tmp/herdr-orchestrator/<archive-session>/events.jsonl when --archive-session is set.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside herdr.")

    orchestrator = args.orchestrator_pane or focused_pane_id()
    pane_metadata: dict[str, dict] = {}
    if args.pane_file:
        for record in pane_records_from_file(args.pane_file):
            args.pane.append(record["pane_id"])
            pane_metadata[record["pane_id"]] = record
        args.pane = list(dict.fromkeys(args.pane))

    if args.use_herdr_wait and not args.pane:
        parser.error("--use-herdr-wait requires at least one --pane")
    if args.once and args.until_all_terminal:
        parser.error("--once and --until-all-terminal are mutually exclusive")
    if args.close_after_archive and args.once:
        parser.error("--close-after-archive is incompatible with --once; use --until-all-terminal for batch cleanup")
    if args.close_after_archive and (not args.archive_session or args.no_archive):
        parser.error("--close-after-archive requires --archive-session and archival collection")
    event_log = args.event_log or str(event_log_default(args.event_session or args.archive_session) or "")
    if event_log:
        append_event(
            event_log,
            {
                "event": "watch_start",
                "status": "running",
                "orchestrator_pane": orchestrator,
                "panes": args.pane,
                "archive_session": args.archive_session,
                "progress": args.progress,
            },
        )

    if args.use_herdr_wait:
        remaining = list(dict.fromkeys(args.pane))
        completed: list[str] = []
        while remaining:
            pane_id, new_status = wait_until_any_not_working(remaining, min(args.interval, 1.0))
            notify(args, orchestrator, pane_id, "working", new_status, pane_metadata, event_log)
            completed.append(pane_id)
            if args.once:
                return 0
            remaining = [candidate for candidate in remaining if candidate != pane_id]
        if args.close_after_archive:
            closed = close_panes_after_batch(completed)
            if args.notify_mode == "stdout":
                print(f"[herdr] closed archived panes: {', '.join(closed) if closed else '(none)'}", flush=True)
            elif args.notify_mode == "pane":
                send_message(orchestrator, f"[herdr] closed archived panes: {', '.join(closed) if closed else '(none)'}")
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
        if args.until_all_terminal and args.pane and all(
            current.get(pane_id) and current[pane_id] not in NON_TERMINAL for pane_id in wanted
        ):
            completed = []
            for pane_id, old_status in previous.items():
                new_status = current.get(pane_id)
                if old_status in NON_TERMINAL and new_status and new_status not in NON_TERMINAL:
                    notify(args, orchestrator, pane_id, old_status, new_status, pane_metadata, event_log)
                if new_status and new_status not in NON_TERMINAL:
                    completed.append(pane_id)
            if args.close_after_archive:
                closed = close_panes_after_batch(completed)
                if args.notify_mode == "stdout":
                    print(f"[herdr] closed archived panes: {', '.join(closed) if closed else '(none)'}", flush=True)
                elif args.notify_mode == "pane":
                    send_message(orchestrator, f"[herdr] closed archived panes: {', '.join(closed) if closed else '(none)'}")
            return 0
        for pane_id, old_status in previous.items():
            new_status = current.get(pane_id)
            if old_status in NON_TERMINAL and new_status and new_status not in NON_TERMINAL:
                notify(args, orchestrator, pane_id, old_status, new_status, pane_metadata, event_log)
                if args.once:
                    return 0
        if args.until_all_terminal and not args.pane and current and all(
            status not in NON_TERMINAL for status in current.values()
        ):
            return 0
        previous = current


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"watch_workers.py: {exc}", file=sys.stderr)
        raise SystemExit(1)
