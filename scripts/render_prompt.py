#!/usr/bin/env python3
"""Render a YAML prompt template to Markdown for a worker agent."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml


SECTION_LABELS = {
    "role": "Role",
    "goal": "Goal",
    "worktree": "Worktree",
    "inputs": "Inputs",
    "allowed_files": "Allowed files",
    "approved_scope": "Approved scope",
    "forbidden_actions": "Forbidden actions",
    "checks_allowed": "Checks allowed",
    "required_checks_before_staging": "Required checks before staging",
    "task_steps": "Task",
    "questions": "Questions to answer",
    "required_report_sections": "Required report sections",
    "required_final_line": "Required final line",
}

ORDER = [
    "role",
    "goal",
    "worktree",
    "inputs",
    "allowed_files",
    "approved_scope",
    "forbidden_actions",
    "checks_allowed",
    "required_checks_before_staging",
    "task_steps",
    "questions",
    "required_report_sections",
    "required_final_line",
]


def parse_vars(values: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in values:
        if "=" not in item:
            raise ValueError(f"Variable must be key=value: {item}")
        key, value = item.split("=", 1)
        result[key] = value
    return result


def fill(value: Any, variables: dict[str, str]) -> str:
    text = str(value)
    for key, replacement in variables.items():
        text = text.replace("{{" + key + "}}", replacement)
    return text


def render_value(key: str, value: Any, variables: dict[str, str]) -> list[str]:
    label = SECTION_LABELS.get(key, key.replace("_", " ").title())
    lines = [f"{label}:"]
    if isinstance(value, list):
        if key in {"task_steps", "questions"}:
            for index, item in enumerate(value, start=1):
                lines.append(f"{index}. {fill(item, variables)}")
        else:
            lines.extend(f"- {fill(item, variables)}" for item in value)
    else:
        lines.append(fill(value, variables))
    return lines


def render_template(template: dict[str, Any], variables: dict[str, str]) -> str:
    lines: list[str] = []
    rendered = set()
    for key in ORDER:
        if key in template and template[key] not in (None, [], ""):
            if lines:
                lines.append("")
            lines.extend(render_value(key, template[key], variables))
            rendered.add(key)
    for key, value in template.items():
        if key in rendered or value in (None, [], ""):
            continue
        if lines:
            lines.append("")
        lines.extend(render_value(key, value, variables))
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", required=True, help="YAML template path.")
    parser.add_argument("--var", action="append", default=[], help="Template variable key=value. Repeatable.")
    parser.add_argument("--output", help="Write rendered prompt to this file instead of stdout.")
    args = parser.parse_args()

    variables = parse_vars(args.var)
    template = yaml.safe_load(Path(args.template).read_text(encoding="utf-8"))
    if not isinstance(template, dict):
        raise ValueError("Template must be a YAML mapping.")
    rendered = render_template(template, variables)
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
