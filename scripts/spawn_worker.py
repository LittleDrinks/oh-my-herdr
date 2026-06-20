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

from herdr_cli import pane_list
from render_prompt import parse_vars, render_template

import yaml


STATE_DIR = Path("/tmp/herdr-orchestrator")
DEFAULT_SUBMIT_KEYS = "Enter"
DEFAULT_RIGHT_RATIO = 0.62
DEFAULT_STACK_RATIO = 0.50
KIMI_PROMPT_FLAGS = {"-p", "--prompt"}
KIMI_PROMPT_INCOMPATIBLE_FLAGS = {"--auto", "--yolo", "-y", "--yes", "--auto-approve", "--plan"}
READ_ONLY_ROLE_WORDS = ("research", "review", "verifier", "verify", "reflect")


def run_json(args: list[str]) -> dict:
    result = subprocess.run(args, check=True, text=True, capture_output=True)
    return json.loads(result.stdout)


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, check=True, text=True, capture_output=True)


def run_text(args: list[str]) -> str:
    return run(args).stdout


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
    layout = {"right_column_anchor": anchor, "last_worker": last_worker, "workers": workers}
    if isinstance(data.get("stack_target"), str):
        layout["stack_target"] = data["stack_target"]
    if isinstance(data.get("stack_layout"), str):
        layout["stack_layout"] = data["stack_layout"]
    if isinstance(data.get("equal_stack_total"), int):
        layout["equal_stack_total"] = data["equal_stack_total"]
    return layout


def load_layout_raw(orchestrator: str) -> dict:
    path = state_path(orchestrator)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def save_layout(orchestrator: str, layout: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_path(orchestrator).write_text(json.dumps(layout, indent=2) + "\n")


def remove_worker_from_layout(orchestrator: str, worker: str) -> None:
    layout = load_layout_raw(orchestrator)
    if not layout:
        return
    workers = [pane for pane in layout.get("workers", []) if pane != worker]
    if not workers:
        state_path(orchestrator).unlink(missing_ok=True)
        return
    layout["workers"] = workers
    if layout.get("right_column_anchor") == worker:
        layout["right_column_anchor"] = workers[0]
    if layout.get("last_worker") == worker:
        layout["last_worker"] = workers[-1]
    save_layout(orchestrator, layout)


def close_pane(pane_id: str) -> None:
    subprocess.run(["herdr", "pane", "close", pane_id], check=False, text=True, capture_output=True)


def append_pane_file(path: str, result: dict) -> None:
    record = {
        "worker": result["worker"],
        "worker_type": result["worker_type"],
        "pane_id": result["pane_id"],
        "orchestrator_pane": result["orchestrator_pane"],
        "cwd": result["cwd"],
        "sandbox": result["sandbox"],
        "approval": result["approval"],
        "prompt_delivery": result["prompt_delivery"],
        "expected_done_line": result["expected_done_line"],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    if result.get("next_worker_type"):
        record["next_worker_type"] = result["next_worker_type"]
    if result.get("handoff_path"):
        record["handoff_path"] = result["handoff_path"]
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


def vars_dict(args: argparse.Namespace) -> dict[str, str]:
    return parse_vars(args.var)


def infer_role(args: argparse.Namespace, variables: dict[str, str]) -> str:
    role = variables.get("role")
    if role:
        return role
    if args.name:
        return args.name
    return ""


def infer_expected_done_line(args: argparse.Namespace, variables: dict[str, str]) -> str | None:
    if args.expected_done_line:
        return args.expected_done_line
    role = variables.get("role") or args.name
    return f"DONE {role}" if role else None


def default_sandbox_for_role(role: str) -> str:
    lowered = role.lower()
    if any(word in lowered for word in READ_ONLY_ROLE_WORDS):
        return "read-only"
    return "workspace-write"


def equal_stack_ratio(total: int, existing_workers: int) -> float:
    """Return split ratio that yields equal rows while appending to a worker stack."""
    if total < 2:
        raise ValueError("equal stack total must be at least 2")
    if existing_workers < 1:
        raise ValueError("equal stack ratio only applies after the first worker exists")
    if existing_workers >= total:
        raise ValueError("equal stack already contains the requested number of workers")
    return 1 / (total - existing_workers + 1)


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
    parser.add_argument("--sandbox", help="Codex sandbox for worker. Defaults to read-only for researcher/reviewer/verifier/reflector-like roles, otherwise workspace-write.")
    parser.add_argument("--approval", default="never", help="Codex approval policy for worker. Default is never.")
    parser.add_argument("--model", help="Optional Codex model.")
    parser.add_argument("--thinking", default="medium", help="Codex reasoning effort. Use xhigh for researcher/planner, medium for workers.")
    parser.add_argument("--config", action="append", default=[], help="Extra codex -c key=value config. Repeatable.")
    parser.add_argument("--expected-done-line", help="Expected standalone final line for downstream collection metadata. Defaults to DONE <role> when known.")
    parser.add_argument("--next-worker-type", help="Expected worker-proposed next type for watcher --progress metadata. Usually omitted until the worker writes its handoff.")
    parser.add_argument("--handoff-path", help="Expected worker handoff path for watcher --progress metadata. Usually omitted until the worker writes its handoff.")
    parser.add_argument("--inject-prompt", action="store_true", help="Diagnostic mode: start the worker first, then send the prompt into the TUI with herdr send-text.")
    parser.add_argument("--launch-delay", type=float, default=3.0, help="Diagnostic injection mode only: seconds to wait before sending the prompt.")
    parser.add_argument("--submit-keys", type=submit_keys, default=default_submit_keys(), help="Diagnostic injection mode only: key sequence used to submit the prompt after send-text. Default: C-m. Quote space-separated multi-key sequences.")
    parser.add_argument("--no-submit", action="store_true", help="Diagnostic injection mode only: send prompt text but do not submit it.")
    parser.add_argument("--right-ratio", type=valid_ratio, default=DEFAULT_RIGHT_RATIO, help="Ratio for the first right split that creates the worker column. Default: 0.62.")
    parser.add_argument("--stack-ratio", type=valid_ratio, default=DEFAULT_STACK_RATIO, help="Ratio for downward splits inside the worker column. Default: 0.50.")
    parser.add_argument("--stack-target", choices=("last", "anchor"), default="last", help="Pane to split for additional workers. Default: last, which appends at the bottom of the worker stack.")
    parser.add_argument("--equal-stack-total", type=int, help="Expected total workers in this right-column batch. Computes append split ratios for equal-height rows; for 3 workers this uses 1/3 then 1/2.")
    parser.add_argument("--reset-layout-state", action="store_true", help="Clear saved layout state for this orchestrator pane before spawning or printing layout state.")
    parser.add_argument("--print-layout-state", action="store_true", help="Print saved layout state for the orchestrator pane and exit without creating a worker.")
    parser.add_argument("--wait-started", type=float, default=0.0, help="Poll the worker pane for up to N seconds after launch and include a startup snapshot in the output JSON.")
    parser.add_argument("--allow-startup-failure", action="store_true", help="With --wait-started, return launch JSON even if the pane does not become a detected agent. Default is to close the pane and fail.")
    parser.add_argument("--startup-interval", type=float, default=0.5, help="Polling interval for --wait-started. Default: 0.5.")
    parser.add_argument("--startup-lines", type=int, default=80, help="Recent unwrapped output lines to include with --wait-started. Default: 80.")
    parser.add_argument("--pane-file", help="Append launched pane metadata as JSONL. Useful for spawning several workers, then watching all panes together.")
    args = parser.parse_args()

    if os.environ.get("HERDR_ENV") != "1":
        raise RuntimeError("HERDR_ENV is not 1; run this from inside herdr.")

    orchestrator = args.orchestrator_pane or focused_pane()["pane_id"]
    if not pane_exists(orchestrator):
        raise RuntimeError(f"Orchestrator pane not found: {orchestrator}")
    if args.reset_layout_state:
        state_path(orchestrator).unlink(missing_ok=True)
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
    if args.equal_stack_total is not None:
        if args.equal_stack_total < 2:
            parser.error("--equal-stack-total must be at least 2")
        if args.stack_target != "last":
            parser.error("--equal-stack-total requires --stack-target last")

    variables = vars_dict(args)
    role = infer_role(args, variables)
    if args.sandbox is None:
        args.sandbox = default_sandbox_for_role(role)
    expected_done_line = infer_expected_done_line(args, variables)

    layout = load_layout(orchestrator)
    if layout:
        if args.equal_stack_total is not None:
            layout_total = layout.get("equal_stack_total")
            if layout_total is not None and layout_total != args.equal_stack_total:
                parser.error(
                    "--equal-stack-total does not match existing layout state; "
                    "pass --reset-layout-state to start a new batch"
                )
            args.stack_ratio = equal_stack_ratio(args.equal_stack_total, len(layout["workers"]))
        split_target = layout["last_worker"] if args.stack_target == "last" else layout["right_column_anchor"]
        worker = split_pane(split_target, "down", args.stack_ratio)
        layout["last_worker"] = worker
        layout["workers"].append(worker)
        layout["stack_target"] = args.stack_target
        if args.equal_stack_total is not None:
            layout["stack_layout"] = "equal"
            layout["equal_stack_total"] = args.equal_stack_total
    else:
        worker = split_pane(orchestrator, "right", args.right_ratio)
        layout = {"right_column_anchor": worker, "last_worker": worker, "workers": [worker], "stack_target": args.stack_target}
        if args.equal_stack_total is not None:
            layout["stack_layout"] = "equal"
            layout["equal_stack_total"] = args.equal_stack_total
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
        "worker_type": role,
        "pane_id": worker,
        "orchestrator_pane": orchestrator,
        "cwd": args.cwd,
        "sandbox": args.sandbox,
        "approval": args.approval,
        "expected_done_line": expected_done_line,
        "next_worker_type": args.next_worker_type,
        "handoff_path": args.handoff_path,
        "prompt_delivery": "inject" if args.inject_prompt else "initial-argument",
        "submit_keys": args.submit_keys if args.inject_prompt and not args.no_submit else None,
        "layout": layout,
    }
    if args.wait_started > 0:
        result["startup"] = startup_snapshot(worker, args.wait_started, args.startup_interval, args.startup_lines)
        if not result["startup"]["started"] and not args.allow_startup_failure:
            close_pane(worker)
            remove_worker_from_layout(orchestrator, worker)
            print(json.dumps(result, indent=2))
            print(
                "spawn_worker.py: worker pane did not become a detected agent; "
                "closed pane and removed layout state. Pass --allow-startup-failure for diagnostics.",
                file=sys.stderr,
            )
            return 2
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
