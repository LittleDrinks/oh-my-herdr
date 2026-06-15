#!/usr/bin/env python3
"""Spawn a reflector worker to summarize harness problems from archived worker runs."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import yaml

from render_prompt import render_template


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", required=True, help="Session directory under agent-runs/.")
    parser.add_argument("--orchestrator-pane", help="Pane id for spawn_worker.py.")
    parser.add_argument("--cwd", default=".", help="Worker cwd.")
    parser.add_argument("--sandbox", default="read-only", help="Reflector sandbox.")
    parser.add_argument("--thinking", default="xhigh", help="Reflector reasoning effort.")
    args = parser.parse_args()

    run_dir = Path("agent-runs") / args.session
    prompt_file = run_dir / "reflector.prompt.md"
    run_dir.mkdir(parents=True, exist_ok=True)

    template_path = Path(__file__).resolve().parent.parent / "assets" / "reflector-template.yaml"
    template = yaml.safe_load(template_path.read_text(encoding="utf-8"))
    prompt_file.write_text(render_template(template, {"run_dir": str(run_dir)}), encoding="utf-8")

    script = Path(__file__).with_name("spawn_worker.py")
    cmd = [
        str(script),
        "--name",
        "reflector",
        "--prompt-file",
        str(prompt_file),
        "--cwd",
        args.cwd,
        "--sandbox",
        args.sandbox,
        "--thinking",
        args.thinking,
    ]
    if args.orchestrator_pane:
        cmd.extend(["--orchestrator-pane", args.orchestrator_pane])
    subprocess.run(cmd, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
