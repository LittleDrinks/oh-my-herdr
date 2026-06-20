#!/usr/bin/env python3
"""Wait until explicit Herdr worker panes are no longer working."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


WORKING = {"working"}
REMINDER = "[herdr] 记得关闭已经完成任务的 pane。"


def parse_pane_list(stdout: str) -> list[dict[str, Any]]:
    data: Any = json.loads(stdout)
    panes: Any = data
    if isinstance(data, dict):
        result = data.get("result")
        panes = result.get("panes") if isinstance(result, dict) else data.get("panes")
    if not isinstance(panes, list) or not all(isinstance(pane, dict) for pane in panes):
        raise RuntimeError("`herdr pane list` JSON did not contain a panes array")
    return panes


def pane_list() -> list[dict[str, Any]]:
    result = subprocess.run(["herdr", "pane", "list"], check=True, text=True, capture_output=True)
    return parse_pane_list(result.stdout)


def pane_records_from_file(path: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        record = json.loads(line)
        if not isinstance(record.get("pane_id"), str):
            raise RuntimeError(f"Missing pane_id in {path}:{line_number}")
        records.append(record)
    return records


def event_log_default(session: str | None) -> Path | None:
    if not session:
        return None
    return Path("/tmp/herdr-orchestrator") / session / "events.jsonl"


def append_event(path: str | None, payload: dict[str, Any]) -> None:
    if not path:
        return
    event_path = Path(path)
    event_path.parent.mkdir(parents=True, exist_ok=True)
    event = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **payload}
    with event_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


def statuses() -> dict[str, str]:
    result: dict[str, str] = {}
    for pane in pane_list():
        pane_id = pane.get("pane_id")
        status = pane.get("agent_status")
        if isinstance(pane_id, str) and isinstance(status, str):
            result[pane_id] = status
    return result


def load_watch_set(args: argparse.Namespace) -> tuple[list[str], dict[str, dict[str, Any]]]:
    pane_ids = list(args.pane)
    metadata: dict[str, dict[str, Any]] = {}
    if args.pane_file:
        for record in pane_records_from_file(args.pane_file):
            pane_id = record["pane_id"]
            pane_ids.append(pane_id)
            metadata[pane_id] = record
    pane_ids = list(dict.fromkeys(pane_ids))
    if not pane_ids:
        raise RuntimeError("Pass at least one --pane or --pane-file.")
    return pane_ids, metadata


def print_done(event: dict[str, Any]) -> None:
    print(json.dumps(event, ensure_ascii=False, separators=(",", ":")), flush=True)
    print(REMINDER, flush=True)


def emit_done(
    pane_id: str,
    metadata: dict[str, dict[str, Any]],
    old_status: str | None,
    status: str,
    event_log: str | None,
) -> None:
    record = metadata.get(pane_id, {})
    event = {
        "event": "worker_done",
        "pane_id": pane_id,
        "worker": record.get("worker"),
        "worker_type": record.get("worker_type"),
        "old_status": old_status,
        "status": status,
    }
    append_event(event_log, event)
    print_done(event)
    append_event(event_log, {"event": "watch_stop", "reason": "worker_done", "pane_id": pane_id})


def wait_any(pane_ids: list[str], metadata: dict[str, dict[str, Any]], interval: float, event_log: str | None) -> None:
    wanted = set(pane_ids)
    append_event(event_log, {"event": "watch_start", "panes": pane_ids})
    initial = statuses()
    previous = {pane_id: initial.get(pane_id, "missing") for pane_id in wanted}
    seen_working = {pane_id for pane_id, status in previous.items() if status in WORKING}
    while True:
        time.sleep(interval)
        current = statuses()
        for pane_id in pane_ids:
            status = current.get(pane_id, "missing")
            old_status = previous.get(pane_id, "missing")
            if status in WORKING:
                seen_working.add(pane_id)
                continue
            if old_status not in WORKING or pane_id not in seen_working:
                continue
            emit_done(pane_id, metadata, old_status, status, event_log)
            return
        previous = {pane_id: current.get(pane_id, "missing") for pane_id in wanted}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pane", action="append", default=[], help="Worker pane id. Repeatable.")
    parser.add_argument("--pane-file", help="JSONL file written by spawn_worker.py --pane-file.")
    parser.add_argument("--interval", type=float, default=5.0, help="Polling interval in seconds.")
    parser.add_argument("--event-session", help="Write events to /tmp/herdr-orchestrator/<session>/events.jsonl.")
    parser.add_argument("--event-log", help="Write events to this JSONL file.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside Herdr.")
    pane_ids, metadata = load_watch_set(args)
    event_log = args.event_log or str(event_log_default(args.event_session) or "")
    wait_any(pane_ids, metadata, args.interval, event_log)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"watch_workers.py: {exc}", file=sys.stderr)
        raise SystemExit(1)
