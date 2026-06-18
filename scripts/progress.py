#!/usr/bin/env python3
"""Validate worker-proposed workflow progress for the issue delivery loop."""

from __future__ import annotations

import argparse
import json
import sys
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


def validate_transition(current: str, next_worker_type: str, handoff_path: Path, machine_path: Path = DEFAULT_MACHINE) -> dict[str, Any]:
    machine = load_machine(machine_path)
    handoff = validate_handoff(handoff_path)
    allowed = allowed_next(machine, current)
    if next_worker_type not in allowed:
        raise ProgressError(
            f"invalid transition {current} -> {next_worker_type}; allowed: {', '.join(allowed) if allowed else '(none)'}"
        )
    return {
        "status": "accepted",
        "current": current,
        "next_worker_type": next_worker_type,
        "handoff_path": str(handoff),
        "state_machine": str(machine_path),
        "allowed_next": allowed,
        "max_verify_concurrency": machine.get("defaults", {}).get("max_verify_concurrency"),
    }


def result_for_error(current: str, next_worker_type: str, handoff_path: Path, machine_path: Path, exc: Exception) -> dict[str, Any]:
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
    parser.add_argument("--next", dest="next_worker_type", required=True, help="Proposed next worker type.")
    parser.add_argument("--handoff", required=True, help="Path to the worker handoff document.")
    parser.add_argument(
        "--machine",
        default=str(DEFAULT_MACHINE),
        help=f"State machine YAML path. Default: {DEFAULT_MACHINE}",
    )
    args = parser.parse_args()

    handoff_path = Path(args.handoff)
    machine_path = Path(args.machine)
    try:
        result = validate_transition(args.current, args.next_worker_type, handoff_path, machine_path)
        exit_code = 0
    except ProgressError as exc:
        result = result_for_error(args.current, args.next_worker_type, handoff_path, machine_path, exc)
        exit_code = 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
