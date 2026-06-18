#!/usr/bin/env python3
"""Small Herdr CLI compatibility helpers for harness scripts."""

from __future__ import annotations

import json
import subprocess
from typing import Any


PANE_LIST_COMMAND = ["herdr", "pane", "list"]


def parse_pane_list_output(stdout: str) -> list[dict]:
    try:
        data: Any = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("`herdr pane list` did not return JSON output") from exc

    panes: Any = None
    if isinstance(data, dict):
        result = data.get("result")
        if isinstance(result, dict):
            panes = result.get("panes")
        if panes is None:
            panes = data.get("panes")
    elif isinstance(data, list):
        panes = data

    if not isinstance(panes, list):
        raise RuntimeError("`herdr pane list` JSON did not contain a panes array")
    for index, pane in enumerate(panes):
        if not isinstance(pane, dict):
            raise RuntimeError(f"`herdr pane list` panes[{index}] was not an object")
    return panes


def pane_list() -> list[dict]:
    try:
        result = subprocess.run(PANE_LIST_COMMAND, check=True, text=True, capture_output=True)
    except subprocess.CalledProcessError as exc:
        message = (exc.stderr or exc.stdout or "").strip()
        detail = f": {message}" if message else ""
        raise RuntimeError(f"`herdr pane list` failed with exit code {exc.returncode}{detail}") from exc
    return parse_pane_list_output(result.stdout)
