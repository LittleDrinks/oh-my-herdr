#!/usr/bin/env python3
"""Validate worker-proposed workflow progress for the issue delivery loop."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import yaml


DEFAULT_MACHINE = Path(__file__).resolve().parents[1] / "references" / "issue-delivery-loop.yaml"


class ProgressError(Exception):
    """A worker progress proposal is invalid."""


def load_machine(path: Path = DEFAULT_MACHINE) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ProgressError(f"state machine not found: {path}") from exc
    if not isinstance(data, dict):
        raise ProgressError(f"state machine must be a YAML mapping: {path}")
    transitions = data.get("transitions")
    if not isinstance(transitions, dict):
        raise ProgressError("state machine missing transitions mapping")
    return data


def allowed_next(machine: dict[str, Any], current: str) -> list[str]:
    transitions = machine.get("transitions", {})
    if current not in transitions:
        raise ProgressError(f"unknown current worker type: {current}")
    allowed = transitions[current]
    if not isinstance(allowed, list) or not all(isinstance(item, str) for item in allowed):
        raise ProgressError(f"transition list for {current} must be a string array")
    return allowed


def validate_handoff(path: Path) -> Path:
    if not path.exists():
        raise ProgressError(f"handoff file does not exist: {path}")
    if not path.is_file():
        raise ProgressError(f"handoff path is not a file: {path}")
    return path


def load_handoff(path: Path) -> dict[str, Any]:
    handoff = validate_handoff(path)
    text = handoff.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ProgressError(f"handoff is not valid YAML/JSON: {path}: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ProgressError(f"handoff must be a YAML/JSON mapping when --next is omitted: {path}")
    return data


def resolve_next_worker_type(explicit_next: str | None, handoff_path: Path) -> tuple[str, dict[str, Any]]:
    if explicit_next:
        validate_handoff(handoff_path)
        try:
            data = load_handoff(handoff_path)
        except ProgressError:
            data = {}
        return explicit_next, data
    data = load_handoff(handoff_path)
    candidate = data.get("next_worker_type")
    if not isinstance(candidate, str) or not candidate.strip():
        raise ProgressError(f"handoff missing next_worker_type: {handoff_path}")
    return candidate.strip(), data


def handoff_brief(data: dict[str, Any]) -> dict[str, Any]:
    brief: dict[str, Any] = {}
    for key in ("status", "summary", "evidence", "changed_files", "blockers"):
        if key in data:
            brief[key] = data[key]
    return brief


def event_log_default(session: str | None) -> Path | None:
    if not session:
        return None
    return Path("/tmp/herdr-orchestrator") / session / "events.jsonl"


def append_event(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        **payload,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


def compact_event(result: dict[str, Any], pane_id: str | None = None) -> dict[str, Any]:
    event = {
        "event": "progress",
        "status": result.get("status"),
        "current": result.get("current"),
        "next_worker_type": result.get("next_worker_type"),
        "handoff_path": result.get("handoff_path"),
        "reason": result.get("reason"),
    }
    if pane_id:
        event["pane_id"] = pane_id
    return event


def validate_transition(current: str, next_worker_type: str | None, handoff_path: Path, machine_path: Path = DEFAULT_MACHINE) -> dict[str, Any]:
    machine = load_machine(machine_path)
    handoff = validate_handoff(handoff_path)
    resolved_next, handoff_data = resolve_next_worker_type(next_worker_type, handoff)
    allowed = allowed_next(machine, current)
    if resolved_next not in allowed:
        raise ProgressError(
            f"invalid transition {current} -> {resolved_next}; allowed: {', '.join(allowed) if allowed else '(none)'}"
        )
    return {
        "status": "accepted",
        "current": current,
        "next_worker_type": resolved_next,
        "handoff_path": str(handoff),
        "handoff": handoff_brief(handoff_data),
        "state_machine": str(machine_path),
        "allowed_next": allowed,
        "max_verify_concurrency": machine.get("defaults", {}).get("max_verify_concurrency"),
    }


def result_for_error(current: str, next_worker_type: str | None, handoff_path: Path, machine_path: Path, exc: Exception) -> dict[str, Any]:
    return {
        "status": "blocked",
        "current": current,
        "next_worker_type": next_worker_type,
        "handoff_path": str(handoff_path),
        "state_machine": str(machine_path),
        "reason": str(exc),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current", required=True, help="Current worker type, e.g. plan or verify.")
    parser.add_argument("--next", dest="next_worker_type", help="Proposed next worker type. If omitted, read next_worker_type from --handoff YAML/JSON.")
    parser.add_argument("--handoff", required=True, help="Path to the worker handoff document.")
    parser.add_argument(
        "--machine",
        default=str(DEFAULT_MACHINE),
        help=f"State machine YAML path. Default: {DEFAULT_MACHINE}",
    )
    parser.add_argument("--event-log", help="Append a compact progress event to this JSONL file.")
    parser.add_argument("--session", help="Append progress events to /tmp/herdr-orchestrator/<session>/events.jsonl.")
    parser.add_argument("--pane-id", help="Optional worker pane id to include in the progress event.")
    args = parser.parse_args()

    handoff_path = Path(args.handoff)
    machine_path = Path(args.machine)
    try:
        result = validate_transition(args.current, args.next_worker_type, handoff_path, machine_path)
        exit_code = 0
    except ProgressError as exc:
        result = result_for_error(args.current, args.next_worker_type, handoff_path, machine_path, exc)
        exit_code = 2
    event_log = Path(args.event_log) if args.event_log else event_log_default(args.session)
    if event_log:
        append_event(event_log, compact_event(result, args.pane_id))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
