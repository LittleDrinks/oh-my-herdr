#!/usr/bin/env python3
"""Start a herdr worker without destroying the orchestrator pane layout."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

from render_prompt import parse_vars, render_template

import yaml


STATE_DIR = Path("/tmp/herdr-orchestrator")


def run_json(args: list[str]) -> dict:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, check=True, text=True, capture_output=True)


def pane_list() -> list[dict]:
    return run_json(["herdr", "pane", "list"])["result"]["panes"]


def focused_pane() -> dict:
    for pane in pane_list():
        if pane.get("focused"):
            return pane
    raise RuntimeError("No focused herdr pane found; pass --orchestrator-pane explicitly.")


def pane_exists(pane_id: str) -> bool:
    return any(pane.get("pane_id") == pane_id for pane in pane_list())


def split_pane(target: str, direction: str) -> str:
    data = run_json(["herdr", "pane", "split", target, "--direction", direction, "--no-focus"])
    return data["result"]["pane"]["pane_id"]


def state_path(orchestrator: str) -> Path:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in orchestrator)
    return STATE_DIR / f"{safe}.json"


def load_anchor(orchestrator: str) -> str | None:
    path = state_path(orchestrator)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return None
    anchor = data.get("right_stack_anchor")
    if isinstance(anchor, str) and pane_exists(anchor):
        return anchor
    return None


def save_anchor(orchestrator: str, anchor: str) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_path(orchestrator).write_text(json.dumps({"right_stack_anchor": anchor}, indent=2) + "\n")


def read_prompt(args: argparse.Namespace) -> str:
    if args.template:
        variables = parse_vars(args.var)
        template = yaml.safe_load(Path(args.template).read_text(encoding="utf-8"))
        if not isinstance(template, dict):
            raise RuntimeError("Template must be a YAML mapping.")
        return render_template(template, variables)
    if args.prompt_file:
        return Path(args.prompt_file).read_text()
    if args.prompt:
        return args.prompt
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise RuntimeError("Provide --prompt, --prompt-file, or stdin.")


def build_command(args: argparse.Namespace) -> str:
    if args.command:
        return args.command
    codex_args = [
        "codex",
        "-C",
        args.cwd,
        "-s",
        args.sandbox,
        "-a",
        args.approval,
    ]
    if args.model:
        codex_args.extend(["-m", args.model])
    if args.thinking:
        codex_args.extend(["-c", f'model_reasoning_effort="{args.thinking}"'])
    for config in args.config:
        codex_args.extend(["-c", config])
    return " ".join(shlex.quote(part) for part in codex_args)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="Human-readable worker name for logs/prompts.")
    parser.add_argument("--template", help="YAML prompt template path.")
    parser.add_argument("--var", action="append", default=[], help="Template variable key=value. Repeatable.")
    parser.add_argument("--prompt", help="Worker prompt text.")
    parser.add_argument("--prompt-file", help="File containing worker prompt text.")
    parser.add_argument("--command", help="Raw command to run instead of codex exec.")
    parser.add_argument("--cwd", default=os.getcwd(), help="Worker cwd. Defaults to current directory.")
    parser.add_argument("--orchestrator-pane", help="Pane id for the orchestrator. Defaults to focused pane.")
    parser.add_argument("--sandbox", default="workspace-write", help="Codex sandbox for worker.")
    parser.add_argument("--approval", default="on-request", help="Codex approval policy for worker. Default is auto/on-request.")
    parser.add_argument("--model", help="Optional Codex model.")
    parser.add_argument("--thinking", default="medium", help="Codex reasoning effort. Use xhigh for researcher/planner, medium for workers.")
    parser.add_argument("--config", action="append", default=[], help="Extra codex -c key=value config. Repeatable.")
    parser.add_argument("--launch-delay", type=float, default=3.0, help="Seconds to wait before sending the prompt.")
    parser.add_argument("--no-submit", action="store_true", help="Send prompt text but do not press Enter.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside herdr.")

    orchestrator = args.orchestrator_pane or focused_pane()["pane_id"]
    if not pane_exists(orchestrator):
        raise RuntimeError(f"Orchestrator pane not found: {orchestrator}")

    anchor = load_anchor(orchestrator)
    if anchor:
        worker = split_pane(anchor, "down")
    else:
        worker = split_pane(orchestrator, "right")
    save_anchor(orchestrator, worker)

    prompt = read_prompt(args)
    command = build_command(args)
    run(["herdr", "pane", "run", worker, command])
    if args.launch_delay > 0:
        time.sleep(args.launch_delay)
    run(["herdr", "pane", "send-text", worker, prompt])
    if not args.no_submit:
        run(["herdr", "pane", "send-keys", worker, "Enter"])

    print(json.dumps({"worker": args.name, "pane_id": worker, "orchestrator_pane": orchestrator}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"spawn_worker.py: {exc}", file=sys.stderr)
        raise SystemExit(1)
