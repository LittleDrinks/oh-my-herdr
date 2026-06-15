---
name: herdr-orchestrator
description: Coordinate coding work as a strict orchestrator through herdr worker panes and agents. Use when the user asks Codex to act as an orchestrator, delegate work, split agents, supervise GitHub issues, run tests through workers, keep the main pane read-only, avoid direct edits/commits, or manage herdr pane layout and worker completion notifications.
---

# Herdr Orchestrator

## Overview

Act as a coordinator, not an implementer. Keep the main Codex pane focused on task selection,
worker prompts, status collection, risk review, and user confirmation.

Before long-running work, load `references/plan-execute-verify.yaml` and follow it as the workflow
state machine. Keep project-specific commands in worker prompts so this skill remains reusable.

## Hard Rules

- Do not edit files, run `apply_patch`, or write generated code from the orchestrator pane.
- Do not run project tests, builds, linters, or app commands from the orchestrator pane.
- Do not run `git add`, `git commit`, `git push`, merge, or close issues without explicit user confirmation.
- Do not submit frontend visual migration work without explicit user confirmation.
- Do use the orchestrator pane for read-only inspection, herdr control, worker prompts, and summaries.
- Do require workers to run project validation in the environment required by the repo docs.
- Do keep worker output, logs, screenshots, and temporary notes out of git unless the user explicitly asks.

## Workflow

1. Load `references/plan-execute-verify.yaml` for phase order, role boundaries, gates, and stop conditions.
2. Read the request, repo instructions, issue context, and current git state.
3. Decide the smallest independent worker tasks: research, implementation, verification, review, or commit flow.
4. Start workers with `scripts/spawn_worker.py`; keep the orchestrator pane as the stable upper-left pane.
5. Start `scripts/watch_workers.py` when waiting on long-running workers and ask it to notify the orchestrator pane.
6. Collect worker outputs with `scripts/collect_worker.py` when useful for auditability.
7. At flow close, run `scripts/reflect_flow.py` to spawn a reflector worker over archived pane output.
8. Reconcile disagreements, request follow-up workers when needed, and report decision-ready status to the user.
9. Only after explicit approval, delegate Git/GitHub mechanics to a committer worker using `assets/committer-template.yaml`.

## Worker Layout

Use `scripts/spawn_worker.py` instead of manually alternating right and down splits. The script:

- Splits the first worker to the right of the orchestrator pane.
- Splits later workers downward from the right-side worker stack.
- Stores only ephemeral layout state in `/tmp/herdr-orchestrator`.
- Leaves focus on the orchestrator pane when herdr supports `--no-focus`.
- Starts an interactive `codex` process, waits briefly, then sends the prompt into the worker UI.
- Defaults Codex workers to auto/on-request approvals and `medium` reasoning effort. Use `--thinking xhigh` for researcher/planner workers.

Typical use:

```bash
.codex/skills/herdr-orchestrator/scripts/spawn_worker.py \
  --name issue-114-tests \
  --template .codex/skills/herdr-orchestrator/assets/worker-template.yaml \
  --var role=issue-114-tests \
  --var goal="Run the containerized validation for issue #114." \
  --var worktree="$PWD" \
  --var allowed_files="backend/database.py backend/test_submit_flow.py" \
  --var checks_allowed="docker compose run --rm app python -m py_compile backend/database.py backend/test_submit_flow.py"
```

For custom one-off prompts, pass `--prompt-file` or `--prompt`.

## Prompt Contract

Use YAML templates for non-trivial workers. Preserve the contract:

- One narrow role and goal.
- Exact allowed files or globs.
- Explicit forbidden actions.
- Checks allowed, preferably containerized when the repo requires it.
- Required report sections.
- Required standalone final line: `DONE <role>`.

Use `assets/worker-template.yaml` for ordinary workers, `assets/committer-template.yaml` only after the user approves the exact Git/GitHub action, and `assets/reflector-template.yaml` for flow-close reflection prompts.
Use `assets/reflector-template.yaml` for flow-close reflection prompts; edit that YAML instead of
hard-coding reflector questions in scripts.

## Completion Monitoring

Use `scripts/watch_workers.py` to detect worker state changes. It polls `herdr pane list`, tracks panes whose
agent status changes from `working` to anything else, and sends a short reminder into the orchestrator pane.

```bash
.codex/skills/herdr-orchestrator/scripts/watch_workers.py \
  --orchestrator-pane w123-1 \
  --once
```

Use `--once` for a single notification cycle. Omit `--once` to keep watching until interrupted.
Pass `--archive-session <name>` to automatically collect worker pane output when a worker leaves `working`.

## Collection

After a worker finishes, collect its visible pane output before closing it:

```bash
.codex/skills/herdr-orchestrator/scripts/collect_worker.py \
  --pane w123-2 \
  --session issue-114-tests \
  --role backend-cache-tests \
  --close
```

The collector writes under `agent-runs/<session>/`:

- `<prefix>.final.txt`: unwrapped text capture
- `<prefix>.final.ansi`: ANSI capture for UI debugging
- `<prefix>.run.json`: pane metadata and artifact paths

Review the captured output and the current diff yourself before trusting a worker result.

## Reflection

At the end of a flow, spawn a reflector worker to inspect archived panes and summarize harness problems:

```bash
.codex/skills/herdr-orchestrator/scripts/reflect_flow.py \
  --session issue-114-tests \
  --orchestrator-pane w123-1
```

The reflector should focus on orchestration quality: prompt delivery, status detection, notification,
collection, role boundaries, gates, and YAML/script changes needed before the next long run.

## Worker Prompt Requirements

Every worker prompt must include:

- Scope: exact issue, files, or behavior under review.
- Authority: whether the worker may edit files, run tests, or only inspect.
- Environment: repo-required validation commands, usually containerized.
- Boundaries: files or domains that must not be touched.
- Output contract: finish with `DONE <worker-name>` and list commands, results, changed files, and blockers.

## Reporting

Report as orchestrator:

- Worker name and status.
- What changed, if edits were permitted.
- Validation evidence with exact commands.
- Findings, disagreements, or residual risks.
- User confirmations needed before commit, push, merge, frontend submission, or issue closure.
