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
DEFAULT_SUBMIT_KEYS = "C-m"
DEFAULT_RIGHT_RATIO = 0.62
DEFAULT_STACK_RATIO = 0.50
KIMI_PROMPT_FLAGS = {"-p", "--prompt"}
KIMI_PROMPT_INCOMPATIBLE_FLAGS = {"--auto", "--yolo", "-y", "--yes", "--auto-approve", "--plan"}


def run_json(args: list[str]) -> dict:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, check=True, text=True, capture_output=True)


def run_text(args: list[str]) -> str:
    return run(args).stdout


def pane_list() -> list[dict]:
    return run_json(["herdr", "pane", "list"])["result"]["panes"]


def pane_by_id(pane_id: str) -> dict | None:
    for pane in pane_list():
        if pane.get("pane_id") == pane_id:
            return pane
    return None


def focused_pane() -> dict:
    for pane in pane_list():
        if pane.get("focused"):
            return pane
    raise RuntimeError("No focused herdr pane found; pass --orchestrator-pane explicitly.")


def pane_exists(pane_id: str) -> bool:
    return pane_by_id(pane_id) is not None


def pane_recent_output(pane_id: str, lines: int) -> str:
    try:
        return run_text([
            "herdr",
            "pane",
            "read",
            pane_id,
            "--source",
            "recent-unwrapped",
            "--lines",
            str(lines),
        ])
    except subprocess.CalledProcessError as exc:
        return exc.stderr.strip() or exc.stdout.strip()


def split_pane(target: str, direction: str, ratio: float | None = None) -> str:
    command = ["herdr", "pane", "split", target, "--direction", direction, "--no-focus"]
    if ratio is not None:
        command.extend(["--ratio", f"{ratio:g}"])
    data = run_json(command)
    return data["result"]["pane"]["pane_id"]


def state_path(orchestrator: str) -> Path:
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in orchestrator)
    return STATE_DIR / f"{safe}.json"


def valid_ratio(value: str) -> float:
    try:
        ratio = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("ratio must be a number") from exc
    if not 0 < ratio < 1:
        raise argparse.ArgumentTypeError("ratio must be greater than 0 and less than 1")
    return ratio


def submit_keys(value: str) -> list[str]:
    keys = shlex.split(value)
    if not keys:
        raise argparse.ArgumentTypeError("submit keys must not be empty")
    return keys


def default_submit_keys() -> list[str]:
    return submit_keys(os.environ.get("HERDR_WORKER_SUBMIT_KEYS", DEFAULT_SUBMIT_KEYS))


def command_invokes_kimi(parts: list[str]) -> bool:
    if not parts:
        return False
    command = Path(parts[0]).name
    return command == "kimi"


def direct_kimi_prompt_error(command: str) -> str | None:
    try:
        parts = shlex.split(command)
    except ValueError:
        return None
    if not command_invokes_kimi(parts):
        return None

    flags = set()
    for part in parts[1:]:
        flag = part.split("=", 1)[0]
        flags.add(flag)
    if not flags.intersection(KIMI_PROMPT_FLAGS):
        return None
    incompatible = sorted(flags.intersection(KIMI_PROMPT_INCOMPATIBLE_FLAGS))
    if not incompatible:
        return None
    return (
        "Kimi direct --command cannot combine -p/--prompt with "
        f"{', '.join(incompatible)}. Use `kimi -p` alone for non-interactive prompt mode; "
        "use interactive `kimi --auto` with `--inject-prompt` if prompt injection is intended."
    )


def startup_snapshot(pane_id: str, timeout: float, interval: float, lines: int) -> dict:
    deadline = time.monotonic() + timeout
    pane = pane_by_id(pane_id)
    while time.monotonic() < deadline:
        pane = pane_by_id(pane_id)
        if pane and pane.get("agent") and pane.get("agent_session") and pane.get("agent_status") != "unknown":
            break
        time.sleep(interval)

    output = pane_recent_output(pane_id, lines)
    return {
        "pane": pane,
        "recent_output": output,
        "started": bool(
            pane
            and pane.get("agent")
            and pane.get("agent_session")
            and pane.get("agent_status") in {"working", "idle", "blocked", "done"}
        ),
    }


def load_layout(orchestrator: str) -> dict:
    path = state_path(orchestrator)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}

    anchor = data.get("right_column_anchor") or data.get("right_stack_anchor")
    last_worker = data.get("last_worker") or anchor
    if not isinstance(anchor, str) or not pane_exists(anchor):
        return {}
    if not isinstance(last_worker, str) or not pane_exists(last_worker):
        last_worker = anchor
    workers = [pane for pane in data.get("workers", []) if isinstance(pane, str) and pane_exists(pane)]
    if anchor not in workers:
        workers.insert(0, anchor)
    if last_worker not in workers:
        workers.append(last_worker)
    return {"right_column_anchor": anchor, "last_worker": last_worker, "workers": workers}


def save_layout(orchestrator: str, layout: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_path(orchestrator).write_text(json.dumps(layout, indent=2) + "\n")


def append_pane_file(path: str, result: dict) -> None:
    record = {
        "worker": result["worker"],
        "pane_id": result["pane_id"],
        "orchestrator_pane": result["orchestrator_pane"],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    pane_file = Path(path)
    pane_file.parent.mkdir(parents=True, exist_ok=True)
    with pane_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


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


def build_command(args: argparse.Namespace, prompt: str) -> str:
    if args.command:
        if args.inject_prompt:
            return args.command
        return f"{args.command} {shlex.quote(prompt)}"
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
    if not args.inject_prompt:
        codex_args.append(prompt)
    return " ".join(shlex.quote(part) for part in codex_args)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", help="Human-readable worker name for logs/prompts.")
    parser.add_argument("--template", help="YAML prompt template path.")
    parser.add_argument("--var", action="append", default=[], help="Template variable key=value. Repeatable.")
    parser.add_argument("--prompt", help="Worker prompt text.")
    parser.add_argument("--prompt-file", help="File containing worker prompt text.")
    parser.add_argument("--command", help="Raw command to run instead of codex. In direct mode, the prompt is appended as the final argument.")
    parser.add_argument("--cwd", default=os.getcwd(), help="Worker cwd. Defaults to current directory.")
    parser.add_argument("--orchestrator-pane", help="Pane id for the orchestrator. Defaults to focused pane.")
    parser.add_argument("--sandbox", default="workspace-write", help="Codex sandbox for worker.")
    parser.add_argument("--approval", default="on-request", help="Codex approval policy for worker. Default is auto/on-request.")
    parser.add_argument("--model", help="Optional Codex model.")
    parser.add_argument("--thinking", default="medium", help="Codex reasoning effort. Use xhigh for researcher/planner, medium for workers.")
    parser.add_argument("--config", action="append", default=[], help="Extra codex -c key=value config. Repeatable.")
    parser.add_argument("--inject-prompt", action="store_true", help="Diagnostic mode: start the worker first, then send the prompt into the TUI with herdr send-text.")
    parser.add_argument("--launch-delay", type=float, default=3.0, help="Diagnostic injection mode only: seconds to wait before sending the prompt.")
    parser.add_argument("--submit-keys", type=submit_keys, default=default_submit_keys(), help="Diagnostic injection mode only: key sequence used to submit the prompt after send-text. Default: C-m. Quote space-separated multi-key sequences.")
    parser.add_argument("--no-submit", action="store_true", help="Diagnostic injection mode only: send prompt text but do not submit it.")
    parser.add_argument("--right-ratio", type=valid_ratio, default=DEFAULT_RIGHT_RATIO, help="Ratio for the first right split that creates the worker column. Default: 0.62.")
    parser.add_argument("--stack-ratio", type=valid_ratio, default=DEFAULT_STACK_RATIO, help="Ratio for downward splits inside the worker column. Default: 0.50.")
    parser.add_argument("--stack-target", choices=("last", "anchor"), default="last", help="Pane to split for additional workers. Default: last, which appends at the bottom of the worker stack.")
    parser.add_argument("--print-layout-state", action="store_true", help="Print saved layout state for the orchestrator pane and exit without creating a worker.")
    parser.add_argument("--wait-started", type=float, default=0.0, help="Poll the worker pane for up to N seconds after launch and include a startup snapshot in the output JSON.")
    parser.add_argument("--startup-interval", type=float, default=0.5, help="Polling interval for --wait-started. Default: 0.5.")
    parser.add_argument("--startup-lines", type=int, default=80, help="Recent unwrapped output lines to include with --wait-started. Default: 80.")
    parser.add_argument("--pane-file", help="Append launched pane metadata as JSONL. Useful for spawning several workers, then watching all panes together.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside herdr.")

    orchestrator = args.orchestrator_pane or focused_pane()["pane_id"]
    if not pane_exists(orchestrator):
        raise RuntimeError(f"Orchestrator pane not found: {orchestrator}")
    if args.print_layout_state:
        print(json.dumps(load_layout(orchestrator), indent=2))
        return 0
    if not args.name:
        parser.error("--name is required unless --print-layout-state is used")
    if args.no_submit and not args.inject_prompt:
        parser.error("--no-submit requires --inject-prompt")
    if args.command:
        kimi_error = direct_kimi_prompt_error(args.command)
        if kimi_error:
            parser.error(kimi_error)

    layout = load_layout(orchestrator)
    if layout:
        split_target = layout["last_worker"] if args.stack_target == "last" else layout["right_column_anchor"]
        worker = split_pane(split_target, "down", args.stack_ratio)
        layout["last_worker"] = worker
        layout["workers"].append(worker)
        layout["stack_target"] = args.stack_target
    else:
        worker = split_pane(orchestrator, "right", args.right_ratio)
        layout = {"right_column_anchor": worker, "last_worker": worker, "workers": [worker], "stack_target": args.stack_target}
    save_layout(orchestrator, layout)

    prompt = read_prompt(args)
    command = build_command(args, prompt)
    run(["herdr", "pane", "run", worker, command])
    if args.inject_prompt:
        if args.launch_delay > 0:
            time.sleep(args.launch_delay)
        run(["herdr", "pane", "send-text", worker, prompt])
        if not args.no_submit:
            run(["herdr", "pane", "send-keys", worker, *args.submit_keys])

    result = {
        "worker": args.name,
        "pane_id": worker,
        "orchestrator_pane": orchestrator,
        "prompt_delivery": "inject" if args.inject_prompt else "initial-argument",
        "submit_keys": args.submit_keys if args.inject_prompt and not args.no_submit else None,
        "layout": layout,
    }
    if args.wait_started > 0:
        result["startup"] = startup_snapshot(worker, args.wait_started, args.startup_interval, args.startup_lines)
    if args.pane_file:
        append_pane_file(args.pane_file, result)

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"spawn_worker.py: {exc}", file=sys.stderr)
        raise SystemExit(1)
