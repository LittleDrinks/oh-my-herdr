#!/usr/bin/env python3
import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

IF_BLOCK = re.compile(r"\{%-?\s*if\s+(\w+)\s*-?%\}(.*?)\{%-?\s*endif\s*-?%\}", re.DOTALL)
FOR_BLOCK = re.compile(r"\{%-?\s*for\s+(\w+)\s+in\s+(\w+)\s*-?%\}(.*?)\{%-?\s*endfor\s*-?%\}", re.DOTALL)
VAR_TOKEN = re.compile(r"\{\{\s*(\w+)\s*\}\}")


def render_template(source: str, context: dict[str, object]) -> str:
    def replace_if(match: re.Match[str]) -> str:
        val = context.get(match.group(1))
        return match.group(2) if val else ""

    def replace_for(match: re.Match[str]) -> str:
        item_name, list_name, body = match.group(1), match.group(2), match.group(3)
        items = context.get(list_name)
        if not isinstance(items, Sequence) or isinstance(items, str):
            return ""
        return "".join(
            re.sub(rf"\{{\{{\s*{re.escape(item_name)}\s*\}}\}}", lambda _, v=str(item): v, body)
            for item in items
        )

    text = IF_BLOCK.sub(replace_if, source)
    text = FOR_BLOCK.sub(replace_for, text)
    text = VAR_TOKEN.sub(lambda m: str(context.get(m.group(1), "")), text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def resolve_template(name: str) -> Path:
    stem = name.removesuffix(".j2")
    cwd_prompts = Path.cwd() / "prompts"
    script_dir = Path(sys.argv[0]).absolute().parent
    candidates = (
        cwd_prompts / f"{stem}.j2",
        cwd_prompts / "shared" / f"{stem}.j2",
        script_dir / f"{stem}.j2",
    )
    for path in candidates:
        if path.is_file():
            return path
    searched = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(f"Template '{stem}.j2' not found (searched: {searched})")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render worker prompt to stdout (zero third-party deps; no temp files)."
    )
    parser.add_argument("role", help="Template name (local prompts/<role>.j2 overrides prompts/shared/<role>.j2)")
    parser.add_argument("--goal", required=True, help="Concise objective or original target spec (What, not How)")
    parser.add_argument("--files", nargs="+", default=[], help="Target or modified repo-relative file paths")
    parser.add_argument("--background", default="", help="Verified factual context (disallowed for reviewer)")
    args = parser.parse_args(argv)

    role_stem = Path(args.role).name.removesuffix(".j2")
    clean_goal = args.goal.strip()
    if not clean_goal:
        parser.error("--goal must be non-empty")
    clean_files = [f.strip() for f in args.files if f.strip()]
    if len(clean_files) != len(args.files):
        parser.error("--files entries must be non-empty")
    clean_bg = args.background.strip()
    if role_stem == "reviewer" and clean_bg:
        parser.error(
            "reviewer disallows --background to prevent anchoring; pass only original target spec in --goal and changed paths in --files"
        )

    try:
        template_path = resolve_template(args.role)
    except FileNotFoundError as exc:
        parser.error(str(exc))

    rendered = render_template(
        template_path.read_text(encoding="utf-8"),
        {"goal": clean_goal, "files": clean_files, "background": clean_bg},
    )
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
