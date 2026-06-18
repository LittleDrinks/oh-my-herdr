#!/usr/bin/env python3
"""Collect herdr worker pane output and metadata under agent-runs/."""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import time
from pathlib import Path

from herdr_cli import pane_list


def run_text(args: list[str]) -> str:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return result.stdout


def run_json(args: list[str]) -> dict:
    return json.loads(run_text(args))


def pane_info(pane_id: str) -> dict:
    for pane in pane_list():
        if pane.get("pane_id") == pane_id:
            return pane
    raise RuntimeError(f"Pane not found: {pane_id}")


def pane_read(pane_id: str, source: str, lines: int, ansi: bool = False) -> str:
    args = ["herdr", "pane", "read", pane_id, "--source", source, "--lines", str(lines)]
    if ansi:
        args.extend(["--format", "ansi"])
    return run_text(args)


def last_nonempty_line(text: str) -> str | None:
    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if stripped:
            return stripped
    return None


def has_standalone_line(text: str, expected: str) -> bool:
    lines = [line.rstrip() for line in text.splitlines()]
    if any(line.strip() == expected for line in lines):
        return True

    expected_parts = expected.split()
    if len(expected_parts) <= 1:
        return False
    expected_words = " ".join(expected_parts)
    window = len(expected_parts) + 2
    for index in range(len(lines)):
        chunk_lines = lines[index : index + window]
        if not chunk_lines:
            continue
        first = chunk_lines[0].strip()
        if not first.startswith(expected_parts[0]):
            continue
        joined = " ".join(part.strip() for part in chunk_lines if part.strip())
        normalized = " ".join(joined.replace("- ", "-").split())
        if normalized == expected_words:
            return True
    return False


def completion_result(text: str, expected_done_line: str | None, collection_kind: str = "final") -> dict:
    final_line = last_nonempty_line(text)
    expected = expected_done_line.strip() if expected_done_line else None
    seen = bool(expected and has_standalone_line(text, expected))
    if collection_kind == "snapshot":
        return {
            "expected_done_line": expected,
            "done_line_seen": seen,
            "observed_final_line": final_line,
            "completion_kind": "snapshot",
            "completion_status": "not_final",
        }
    if not expected:
        return {
            "expected_done_line": None,
            "done_line_seen": False,
            "observed_final_line": final_line,
            "completion_kind": "unvalidated",
            "completion_status": "unknown",
        }

    return {
        "expected_done_line": expected,
        "done_line_seen": seen,
        "observed_final_line": final_line,
        "completion_kind": "expected_done_line" if seen else "missing_expected_done_line",
        "completion_status": "complete" if seen else "incomplete",
    }


def infer_expected_done_line(role: str) -> str | None:
    role = role.strip()
    return f"DONE {role}" if role else None


def artifact_prefix(run_dir: Path, pane_id: str) -> Path:
    safe_pane_id = re.sub(r"[^A-Za-z0-9_.-]+", "-", pane_id).strip("-") or "pane"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return run_dir / f"collect-{stamp}-{time.time_ns()}-{safe_pane_id}"


def parse_changed_files(porcelain_z: str) -> list[str]:
    entries = [entry for entry in porcelain_z.split("\0") if entry]
    changed: list[str] = []
    index = 0
    while index < len(entries):
        entry = entries[index]
        status = entry[:2]
        path = entry[3:] if len(entry) > 3 else ""
        if path:
            changed.append(path)
        if "R" in status or "C" in status:
            index += 1
        index += 1
    return changed


def path_allowed(path: str, patterns: list[str]) -> bool:
    normalized = path.lstrip("./")
    for pattern in patterns:
        clean = pattern.strip().lstrip("./")
        if not clean:
            continue
        if normalized == clean or normalized.startswith(clean.rstrip("/") + "/"):
            return True
        if fnmatch.fnmatch(normalized, clean):
            return True
    return False


def git_postflight(worktree: str | None, allowed_paths: list[str]) -> dict:
    base = {
        "worktree": worktree,
        "available": False,
        "dirty": None,
        "changed_files": [],
        "outside_allowed_paths": [],
        "status_short": "",
        "error": None,
    }
    if not worktree:
        base["error"] = "worker cwd unavailable; pass --worktree or collect from pane-file metadata"
        base["allowed_paths"] = allowed_paths
        base["scope_status"] = "unavailable"
        return base
    try:
        short = subprocess.run(
            ["git", "-C", worktree, "status", "--short"],
            check=True,
            text=True,
            capture_output=True,
        )
        porcelain = subprocess.run(
            ["git", "-C", worktree, "status", "--porcelain=v1", "-z"],
            check=True,
            text=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        base["error"] = str(exc)
        return base

    changed_files = parse_changed_files(porcelain.stdout)
    outside_allowed = []
    if allowed_paths:
        outside_allowed = [path for path in changed_files if not path_allowed(path, allowed_paths)]

    base.update(
        {
            "available": True,
            "dirty": bool(changed_files),
            "changed_files": changed_files,
            "outside_allowed_paths": outside_allowed,
            "status_short": short.stdout,
            "allowed_paths": allowed_paths,
            "scope_status": "unchecked"
            if not allowed_paths
            else ("ok" if not outside_allowed else "outside_allowed_paths"),
        }
    )
    return base


def handoff_metadata(path: str | None) -> dict:
    result = {
        "path": path,
        "exists": False,
        "is_file": False,
        "next_worker_type": None,
        "status": None,
        "summary": None,
        "error": None,
    }
    if not path:
        result["error"] = "handoff path unavailable"
        return result
    handoff = Path(path)
    result["exists"] = handoff.exists()
    result["is_file"] = handoff.is_file()
    if not handoff.exists() or not handoff.is_file():
        return result
    try:
        import yaml

        data = yaml.safe_load(handoff.read_text(encoding="utf-8"))
    except Exception as exc:
        result["error"] = str(exc)
        return result
    if not isinstance(data, dict):
        result["error"] = "handoff is not a mapping"
        return result
    for key in ("next_worker_type", "status", "summary"):
        value = data.get(key)
        if isinstance(value, str):
            result[key] = value
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pane", required=True, help="Worker pane id to collect.")
    parser.add_argument("--session", required=True, help="Run/session name under agent-runs/.")
    parser.add_argument("--role", default="", help="Worker role/name for metadata.")
    parser.add_argument("--lines", type=int, default=2000, help="Lines to capture.")
    parser.add_argument("--collection-kind", choices=("final", "snapshot"), default="final", help="Artifact kind to write. Default: final.")
    parser.add_argument("--snapshot", action="store_true", help="Alias for --collection-kind snapshot.")
    parser.add_argument("--expected-done-line", help="Exact standalone DONE line expected somewhere in the captured transcript. Defaults to DONE <role> when --role is set.")
    parser.add_argument("--worktree", help="Worker git worktree used for postflight dirty-state capture. Usually supplied from pane-file cwd metadata.")
    parser.add_argument("--no-postflight-git", action="store_true", help="Skip postflight git status capture.")
    parser.add_argument("--allowed-path", action="append", default=[], help="Allowed changed path or glob for postflight scope validation. Repeatable.")
    parser.add_argument("--handoff-path", help="Expected worker handoff path. Collector records only compact handoff metadata.")
    parser.add_argument("--close", action="store_true", help="Close the worker pane after collection.")
    args = parser.parse_args()

    collection_kind = "snapshot" if args.snapshot else args.collection_kind
    run_dir = Path("agent-runs") / args.session
    run_dir.mkdir(parents=True, exist_ok=True)

    info = pane_info(args.pane)
    prefix = artifact_prefix(run_dir, args.pane)
    final_txt = prefix.with_suffix(f".{collection_kind}.txt")
    final_ansi = prefix.with_suffix(f".{collection_kind}.ansi")
    metadata_json = prefix.with_suffix(".run.json")
    result_json = prefix.with_suffix(".result.json")

    captured_text = pane_read(args.pane, "recent-unwrapped", args.lines)
    final_txt.write_text(captured_text, encoding="utf-8")
    final_ansi.write_text(pane_read(args.pane, "recent", args.lines, ansi=True), encoding="utf-8")
    completion = completion_result(
        captured_text,
        args.expected_done_line if args.expected_done_line is not None else infer_expected_done_line(args.role),
        collection_kind,
    )
    postflight = None if args.no_postflight_git else git_postflight(args.worktree, args.allowed_path)
    handoff = handoff_metadata(args.handoff_path)

    metadata = {
        "session": args.session,
        "role": args.role,
        "pane_id": args.pane,
        "status": "collected",
        "collection_kind": collection_kind,
        "expected_done_line": completion["expected_done_line"],
        "done_line_seen": completion["done_line_seen"],
        "completion_kind": completion["completion_kind"],
        "completion_status": completion["completion_status"],
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "pane": info,
        "postflight_git": postflight,
        "handoff": handoff,
        "artifacts": {
            f"{collection_kind}_text": str(final_txt),
            f"{collection_kind}_ansi": str(final_ansi),
            "result_json": str(result_json),
        },
        "close_action": "close-pane" if args.close else "kept-open",
    }
    result = {
        "session": args.session,
        "role": args.role,
        "pane_id": args.pane,
        "agent_status": info.get("agent_status"),
        "collection_kind": collection_kind,
        "collected_at": metadata["collected_at"],
        "expected_done_line": completion["expected_done_line"],
        "done_line_seen": completion["done_line_seen"],
        "completion_kind": completion["completion_kind"],
        "completion_status": completion["completion_status"],
        "observed_final_line": completion["observed_final_line"],
        "postflight_git": postflight,
        "handoff": handoff,
        "artifacts": {
            "text": str(final_txt),
            "ansi": str(final_ansi),
            "run_json": str(metadata_json),
        },
    }
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.close:
        subprocess.run(["herdr", "pane", "close", args.pane], check=False, text=True, capture_output=True)

    print(f"Collected pane: {args.pane}")
    print(f"{collection_kind.title()} text: {final_txt}")
    print(f"{collection_kind.title()} ANSI: {final_ansi}")
    print(f"Run metadata: {metadata_json}")
    print(f"Result metadata: {result_json}")
    print(f"Close action: {metadata['close_action']}")
    print(f"Completion status: {completion['completion_status']} ({completion['completion_kind']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
