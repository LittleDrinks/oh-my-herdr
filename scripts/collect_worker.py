#!/usr/bin/env python3
"""Collect herdr worker pane output and metadata under agent-runs/."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path


def run_text(args: list[str]) -> str:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return result.stdout


def run_json(args: list[str]) -> dict:
    return json.loads(run_text(args))


def pane_list() -> list[dict]:
    return run_json(["herdr", "pane", "list"])["result"]["panes"]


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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pane", required=True, help="Worker pane id to collect.")
    parser.add_argument("--session", required=True, help="Run/session name under agent-runs/.")
    parser.add_argument("--role", default="", help="Worker role/name for metadata.")
    parser.add_argument("--lines", type=int, default=2000, help="Lines to capture.")
    parser.add_argument("--close", action="store_true", help="Close the worker pane after collection.")
    args = parser.parse_args()

    run_dir = Path("agent-runs") / args.session
    run_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    prefix = run_dir / f"collect-{stamp}"

    info = pane_info(args.pane)
    final_txt = prefix.with_suffix(".final.txt")
    final_ansi = prefix.with_suffix(".final.ansi")
    metadata_json = prefix.with_suffix(".run.json")

    final_txt.write_text(pane_read(args.pane, "recent-unwrapped", args.lines), encoding="utf-8")
    final_ansi.write_text(pane_read(args.pane, "recent", args.lines, ansi=True), encoding="utf-8")

    metadata = {
        "session": args.session,
        "role": args.role,
        "pane_id": args.pane,
        "status": "collected",
        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "pane": info,
        "artifacts": {
            "final_text": str(final_txt),
            "final_ansi": str(final_ansi),
        },
        "close_action": "close-pane" if args.close else "kept-open",
    }
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.close:
        subprocess.run(["herdr", "pane", "close", args.pane], check=False, text=True, capture_output=True)

    print(f"Collected pane: {args.pane}")
    print(f"Final text: {final_txt}")
    print(f"Final ANSI: {final_ansi}")
    print(f"Run metadata: {metadata_json}")
    print(f"Close action: {metadata['close_action']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
