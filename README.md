# Herdr Orchestrator Skill

A lightweight Codex skill for visible, reusable orchestration through Herdr panes.

The main agent acts as an orchestrator only: it plans, dispatches workers, watches status,
collects pane output, triggers reflection, and asks for human confirmation before Git/GitHub
actions. Implementation, verification, review, and commit flow are delegated to visible workers.

## Install

Copy this folder into a Codex skills directory:

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -a herdr-orchestrator-skill "${CODEX_HOME:-$HOME/.codex}/skills/herdr-orchestrator"
```

Then invoke it with:

```text
$herdr-orchestrator
```

## Requirements

- Run inside Herdr: `HERDR_ENV=1`
- `herdr` CLI on `PATH`
- Python 3 with PyYAML
- Codex CLI for Codex workers

## Core Files

- `SKILL.md`: orchestrator rules and operating guide
- `references/plan-execute-verify.yaml`: reusable workflow state machine
- `assets/*.yaml`: worker, committer, and reflector prompt templates
- `scripts/render_prompt.py`: YAML template to Markdown prompt renderer
- `scripts/spawn_worker.py`: visible worker launcher
- `scripts/watch_workers.py`: worker status watcher and notifier
- `scripts/collect_worker.py`: pane output archiver
- `scripts/reflect_flow.py`: reflector worker launcher

## Example

```bash
scripts/spawn_worker.py \
  --name smoke-worker \
  --template assets/worker-template.yaml \
  --var role=smoke-worker \
  --var goal="Run a read-only smoke check." \
  --var worktree="$PWD" \
  --var allowed_files="none" \
  --var checks_allowed="date" \
  --sandbox read-only \
  --thinking medium
```

## Workflow

1. Load `references/plan-execute-verify.yaml`.
2. Spawn narrow workers from YAML prompt templates.
3. Watch Herdr worker status changes.
4. Archive pane output under `agent-runs/<session>/`.
5. Spawn a reflector worker at flow close to identify harness problems.
6. Use a committer worker only after explicit human approval.
