# Herdr Orchestrator Skill

A lightweight Codex skill for visible, reusable orchestration through Herdr panes.

The main agent acts as an orchestrator only: it plans, dispatches workers, watches status,
reads structured handoffs/events, triggers reflection, and asks for human confirmation before Git/GitHub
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

`spawn_worker.py` records the expected final `DONE <role>` line in its launch JSON and in `--pane-file`
JSONL records. Researcher, verifier, reviewer, and reflector-like role names default to `--sandbox read-only`;
other Codex workers default to `workspace-write`. Pass `--sandbox` explicitly when a role name would otherwise
choose the wrong default.

## Kimi Direct Commands

For non-interactive Kimi workers, use `--command "kimi -p"` or `--command "kimi --prompt"` and let
`spawn_worker.py` append the rendered prompt. Do not combine Kimi prompt mode with `--auto`, `--yolo`,
`-y`, `--yes`, `--auto-approve`, or `--plan`; the harness rejects those combinations before creating a
pane. For the normal harness Kimi flow, use interactive `kimi --auto` with `--inject-prompt` so Kimi
starts first in auto permission mode and receives the prompt afterward. Use `kimi --yolo` with
`--inject-prompt` only when full automatic approval is intended.

## Startup Detection

Pass `--wait-started <seconds>` to `scripts/spawn_worker.py` to include a Herdr startup snapshot in the
launch JSON. Consider the worker started when the pane exists, `agent` is detected, `agent_session` is
populated, and `agent_status` is known, usually `working`. If the pane exists but `agent_status` remains
`unknown` and recent output shows a CLI error, treat the launch as failed. By default, `--wait-started`
closes the failed pane, removes its saved layout entry, and exits nonzero. Pass `--allow-startup-failure`
only for diagnostics where keeping a non-agent pane is intentional.

## Codex Trust Prompt Workaround

For harness repo workers, keep the worker cwd in an already trusted project and pass the harness repo as
an additional writable root/config. Avoid `-C /home/q2635/wsl-workspace/herdr-orchestrator` in automated
Codex worker commands unless the user explicitly approves trusting that directory.

## Workflow

1. Load `references/plan-execute-verify.yaml`.
2. Spawn narrow workers from YAML prompt templates.
3. Watch Herdr worker status changes.
4. Read worker handoff YAML and `/tmp/herdr-orchestrator/<session>/events.jsonl`.
5. Archive pane output only for cold audit, failures, or reflection evidence.
6. Spawn a reflector worker at flow close to identify harness problems.
7. Use a committer worker only after explicit human approval.

## Worker Watching

Use `scripts/watch_workers.py` instead of asking the main agent to repeatedly inspect panes. The watcher is an
external process, so its polling or `herdr wait` calls do not spend model tokens while workers are busy.

When worker pane ids are known from `spawn_worker.py`, prefer:

```bash
scripts/watch_workers.py --orchestrator-pane w123-1 --pane w123-2 --use-herdr-wait --once
```

`--once` means "wake on the first worker transition". For a batch where the orchestrator should wait until
every scoped pane has left `working`, use explicit batch-complete mode:

```bash
scripts/watch_workers.py \
  --orchestrator-pane w123-1 \
  --pane-file /tmp/herdr-orchestrator/my-run.panes.jsonl \
  --use-herdr-wait \
  --until-all-terminal \
  --archive-session my-run \
  --close-after-archive
```

The default `--notify-mode pane` injects one short line into the orchestrator pane when a worker leaves
`working`. Use `--notify-mode stdout` for terminal supervision or `--notify-mode none` for archive-only runs.

For a right-column batch that should be visually equal-height, pass the same `--equal-stack-total` to every
spawn in the batch and reset stale layout state on the first spawn:

```bash
scripts/spawn_worker.py --orchestrator-pane w123-1 --pane-file "$PANES" \
  --name worker-a --equal-stack-total 3 --reset-layout-state ...
scripts/spawn_worker.py --orchestrator-pane w123-1 --pane-file "$PANES" \
  --name worker-b --equal-stack-total 3 ...
scripts/spawn_worker.py --orchestrator-pane w123-1 --pane-file "$PANES" \
  --name worker-c --equal-stack-total 3 ...
```

## Collection Metadata

Collector output is cold audit, not the normal handoff path. The hot path is the worker handoff YAML plus
structured events written by `watch_workers.py` and `progress.py`. Use `watch_workers.py --event-session <name>
--no-archive` when you want structured events without transcript collection.

`scripts/collect_worker.py` writes `.final.txt`, `.final.ansi`, `.run.json`, and `.result.json` artifacts by
default. Use `--collection-kind snapshot` for interim captures. Final collection validates that the captured
transcript contains a standalone line exactly matching `--expected-done-line`, or `DONE <role>` when `--role`
is provided, and records `expected_done_line`, `done_line_seen`, `completion_kind`, `completion_status`, and
`observed_final_line` for diagnostics.

The collector also records compact handoff metadata when `--handoff-path` is provided and `git status`
postflight metadata for the worker cwd passed via `--worktree`; when archiving from a
`spawn_worker.py --pane-file`, `watch_workers.py` forwards the recorded `cwd` and handoff path. If no worker cwd
is available, postflight metadata is marked unavailable instead of using the orchestrator's current directory.
Add `--allowed-path <path-or-glob>` to flag dirty files outside the worker's approved scope, or
`--no-postflight-git` when skipping git status capture.

## Issue Delivery Progress

`scripts/progress.py` validates a worker's proposed next step against
`references/issue-delivery-loop.yaml`. Workers do not choose arbitrary graph edges; they produce a YAML handoff
file containing a single `next_worker_type`, then the orchestrator validates the transition.

```bash
scripts/progress.py \
  --current plan \
  --handoff /tmp/herdr-orchestrator/my-run/plan-handoff.yaml \
  --session my-run
```

`--next implement` remains available for compatibility, but new worker prompts should put the route in the
handoff file. `--session` writes a compact progress event to
`/tmp/herdr-orchestrator/<session>/events.jsonl`.

The default loop is:

```text
plan -> implement -> verify* -> ci -> pr
  ^          |         |       |     |
  +----------+---------+-------+-----+
                         \
                          -> ready_for_human_review
```

Verify workers may run in parallel; the default max concurrency is 3. Verify failures, CI failures, and PR review
conversations return to `plan` for fix/rebuttal/scope decisions. Product-direction disputes should return
`block` and stop the loop.

Watcher integration can validate progress as soon as a worker pane leaves `working`:

```bash
scripts/watch_workers.py \
  --orchestrator-pane p_1 \
  --pane-file /tmp/herdr-orchestrator/my-run.panes.jsonl \
  --use-herdr-wait \
  --once \
  --event-session my-run \
  --no-archive \
  --progress \
  --current-worker-type plan \
  --handoff-path /tmp/herdr-orchestrator/my-run/plan-handoff.yaml
```
