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
   For issue delivery loops, also load `references/issue-delivery-loop.yaml` and validate worker handoffs with
   `scripts/progress.py` before spawning the next worker.
2. Read the request, repo instructions, issue context, and current git state.
3. Decide the smallest independent worker tasks: research, implementation, verification, review, or commit flow.
4. For independent tasks, spawn every worker first with `scripts/spawn_worker.py`; do not wait after each spawn.
5. Before starting any wait, run a parallel-opportunity check: ask what useful worker could run while the
   current worker is busy, and spawn any independent research, verification, harness, data, or planning work first.
6. Start one `scripts/watch_workers.py` process over all known worker panes and stop manually polling workers.
   Prefer a long blocking wait over repeated short waits; the watcher is the token-saving mechanism.
7. Treat worker handoff files and `/tmp/herdr-orchestrator/<session>/events.jsonl` as the hot path.
   Do not read full worker transcripts to decide the next step.
8. Collect worker outputs with `scripts/collect_worker.py` only for cold audit, failures, or explicit
   harness reflection. Collector artifacts are not orchestration input.
9. For issue delivery loops, accept only worker handoffs that provide `next_worker_type` and a handoff path.
   Invalid transitions block rather than continuing.
10. At flow close or after failures, run `scripts/reflect_flow.py` over structured events first; archived pane
   output is fallback evidence, not the default context source.
11. Reconcile disagreements, request follow-up workers when needed, and report decision-ready status to the user.
12. Only after explicit approval, delegate Git/GitHub mechanics to a committer worker using `assets/committer-template.yaml`.

### Issue Delivery Loop

Use the constrained loop for product issue delivery:

```text
plan -> implement -> verify* -> ci -> pr
  ^          |         |       |     |
  +----------+---------+-------+-----+
                         \
                          -> ready_for_human_review
```

- `verify*` means checklist-item verification workers may run in parallel, default max concurrency 3.
- Verify failures, CI failures, and PR review conversations route back to `plan`.
- Code-level rebuttals may be handled by workers. Product-direction disputes must route to `block` and stop.
- Human acceptance is not a loop node. `ready_for_human_review` is terminal.
- Workers advance only by writing a handoff document and proposing `next_worker_type`; validate it with:

```bash
scripts/progress.py --current <worker-type> --handoff <handoff.yaml>
```

For compatibility, `--next <next-worker-type>` is still accepted. Prefer putting `next_worker_type` in the
handoff file so handoff is the single hot-path artifact. A minimal handoff is:

```yaml
next_worker_type: verify
status: pass
summary: "One sentence describing what is ready for the next worker."
evidence:
  - "command or artifact path"
changed_files:
  - "relative/path"
blockers: []
```

## Worker Layout

Use `scripts/spawn_worker.py` instead of manually alternating right and down splits. The script:

- Splits the first worker to the right of the orchestrator pane with `--right-ratio` (default `0.62`) so the orchestrator remains readable.
- Splits later workers downward inside the right-side worker stack with `--stack-ratio` (default `0.50`).
- Uses `--stack-target last` by default, which appends each new worker at the bottom of the right column instead of repeatedly squeezing the orchestrator pane. Use `--stack-target anchor` only when you intentionally want to split the first right-column worker.
- For a known-size batch where the right worker column should be equal-height, pass `--equal-stack-total N` on every spawn in that batch. For three workers this computes a 1/3 split for the second worker and a 1/2 split for the third. Use `--reset-layout-state` on the first worker of a fresh batch when stale layout state may exist.
- Stores only ephemeral layout state in `/tmp/herdr-orchestrator`.
- Leaves focus on the orchestrator pane when herdr supports `--no-focus`.
- Starts `codex` with the rendered prompt as the initial `PROMPT` argument by default. This avoids TUI submission races where injected text can remain unsubmitted or escape into the shell.
- Keeps `--inject-prompt` as a diagnostic/manual mode that starts the worker first, waits briefly, sends the prompt into the worker UI, then optionally submits it.
- In diagnostic injection mode only, submits the prompt with `C-m` by default. Override with `--submit-keys "Enter"` or `HERDR_WORKER_SUBMIT_KEYS="Enter"` only when testing prompt-delivery behavior.
- Defaults Codex workers to no approval prompts (`-a never`) and `medium` reasoning effort. Researcher, reviewer, verifier, and reflector-like roles default to `--sandbox read-only`; other roles default to `workspace-write`. Use `--approval on-request` only when interactive approval prompts are intentionally required. Use `--thinking xhigh` for researcher/planner workers.
- Records `expected_done_line` in launch JSON and pane JSONL metadata. Template launches infer this from `--var role=...`; custom launches can pass `--expected-done-line`.
- Can append each launched pane to a JSONL file with `--pane-file`, which makes multi-worker watch commands less error-prone and carries collection metadata into the watcher.
- Always spawn a fresh worker pane for a new prompt. Do not reuse an old worker pane or send a new task into a pane with prior transcript context; collect and close the old pane first when its output is no longer needed.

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

For custom one-off prompts, pass `--prompt-file` or `--prompt`; these are still delivered as Codex's
initial prompt argument by default. For prompt-delivery diagnostics, pass `--inject-prompt`, optionally
with `--no-submit` to leave the prompt staged in the worker UI. Use
`--print-layout-state --orchestrator-pane <pane-id>` to inspect the saved right-column layout state
without spawning another worker.

### Parallel Dispatch Recipe

When tasks are independent, dispatch them as a batch and then wait once:

```bash
PANES=/tmp/herdr-orchestrator/<session>.panes.jsonl

scripts/spawn_worker.py --orchestrator-pane <main-pane-id> --pane-file "$PANES" \
  --name worker-a --equal-stack-total 3 --reset-layout-state --template assets/worker-template.yaml ...
scripts/spawn_worker.py --orchestrator-pane <main-pane-id> --pane-file "$PANES" \
  --name worker-b --equal-stack-total 3 --template assets/worker-template.yaml ...
scripts/spawn_worker.py --orchestrator-pane <main-pane-id> --pane-file "$PANES" \
  --name worker-c --equal-stack-total 3 --template assets/worker-template.yaml ...

scripts/watch_workers.py \
  --orchestrator-pane <main-pane-id> \
  --pane-file "$PANES" \
  --use-herdr-wait \
  --until-all-terminal \
  --archive-session <session> \
  --close-after-archive
```

If more than one worker can run without depending on another worker's output, do not run a watcher between
spawns. The only serial step should be the short pane creation itself. For follow-up work, collect the finished
worker, decide the next narrow task, spawn any newly independent follow-up workers, and return to one watcher
over the current pane set.

### Worker Startup Check

Use `--wait-started <seconds>` when you want the launch JSON to include a startup snapshot from Herdr
after `pane run`. A reliable positive startup signal is: the pane exists, `agent` is detected, an
`agent_session` is present, and `agent_status` is a known lifecycle state such as `working`. Treat a pane
with `agent_status: unknown` plus CLI error text in recent output as a launch failure or unsupported
command shape, even if the pane exists. By default, `--wait-started` closes the failed pane, removes its
saved layout entry, and exits nonzero. Pass `--allow-startup-failure` only for diagnostics where keeping a
non-agent pane is intentional.

### Kimi Direct Commands

For non-interactive Kimi workers, use direct command mode with `kimi -p` or `kimi --prompt` alone and let
`spawn_worker.py` append the rendered worker prompt:

```bash
scripts/spawn_worker.py --name kimi-check --command "kimi -p" --prompt "Inspect this issue."
```

Do not combine Kimi prompt mode with interactive approval flags. These are invalid and are rejected before
the harness splits or starts a pane:

```bash
scripts/spawn_worker.py --name bad --command "kimi -y -p" --prompt "Inspect this issue."
scripts/spawn_worker.py --name bad --command "kimi --auto -p" --prompt "Inspect this issue."
```

Kimi documents `-p`/`--prompt` as non-interactive prompt mode, and it cannot be combined with `--auto`,
`--yolo`, `-y`, `--yes`, `--auto-approve`, or `--plan`. For the normal harness Kimi flow, start Kimi
interactively in auto permission mode and opt into prompt injection explicitly:

```bash
scripts/spawn_worker.py --name kimi-tui --command "kimi --auto" --inject-prompt --prompt "Inspect this issue."
```

Use `kimi --yolo` with `--inject-prompt` only when full automatic approval is intended.

Because Kimi TUI prompt injection depends on startup timing and key handling, use `--wait-started` when
parallel Kimi launch reliability matters, and treat `agent_status: unknown` or visible CLI errors as a failed
launch. Prefer direct `kimi -p` for read-only/research workers. Use interactive `kimi --auto --inject-prompt`
only when the worker needs the TUI approval mode, and keep those launches narrow enough to retry individually.

### Codex Trust Prompts

When launching workers for this harness repository, keep the worker `cwd` in an already trusted project
directory and pass the harness path as an additional writable root/config. Do not launch Codex workers with
`-C /home/q2635/wsl-workspace/herdr-orchestrator` from automation unless the user explicitly approves
trusting that directory; otherwise the worker can block on Codex's directory trust prompt before doing any
work.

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

Use `scripts/watch_workers.py` to detect worker state changes. Start the watcher, then stop manually polling
worker panes from the main agent. Watcher polling and `herdr wait` calls run in an external process, so they
do not burn model tokens while workers are still busy.

```bash
.codex/skills/herdr-orchestrator/scripts/watch_workers.py \
  --orchestrator-pane w123-1 \
  --once
```

When worker pane ids are known from `spawn_worker.py` output, prefer Herdr's wait primitive:

```bash
.codex/skills/herdr-orchestrator/scripts/watch_workers.py \
  --orchestrator-pane w123-1 \
  --pane w123-2 \
  --pane w123-3 \
  --use-herdr-wait \
  --once
```

For batch launches, write pane ids during spawn and consume them in one watcher:

```bash
.codex/skills/herdr-orchestrator/scripts/watch_workers.py \
  --orchestrator-pane w123-1 \
  --pane-file /tmp/herdr-orchestrator/issue-114.panes.jsonl \
  --use-herdr-wait \
  --archive-session issue-114 \
  --once
```

Without explicit `--pane` values, the watcher discovers workers by polling `herdr pane list`, tracks panes whose
agent status changes from `working` to anything else, and notifies once per transition. Use `--once` for a single
notification cycle. Omit `--once` to keep watching until interrupted. Pass `--archive-session <name>` to
automatically collect worker pane output when a worker leaves `working`.

The default `--notify-mode pane` sends one short line into the orchestrator pane. That is the best default when
the main agent must resume promptly. Use `--notify-mode stdout` for shell-level supervision, or `--notify-mode none`
when archival output is sufficient and no pane wake-up is desired. `--once` means "return after the first worker
transition"; it is not a batch-complete wait. Use `--until-all-terminal` when every scoped worker must leave
`working` before the watcher exits.

Use `--event-session <name> --no-archive` for the normal hot path: the watcher writes structured events to
`/tmp/herdr-orchestrator/<session>/events.jsonl` and skips `collect_worker.py`. When `--archive-session` is set
without `--no-archive`, the watcher also calls `collect_worker.py` with `--collection-kind final` by default. If
it reads pane metadata from `--pane-file`, it forwards each worker name, cwd, sandbox, expected DONE line, and
handoff path into the collector. Use `--collection-kind snapshot` only for interim captures where the worker is
not expected to have reached its final report yet.
Add `--close-after-archive` with `--until-all-terminal` to close completed worker panes after all scoped panes
have been archived. The watcher closes pane ids in descending order to reduce Herdr pane-id compaction hazards.

### Long-Running Goal Keepalive

For managed long-running goals, prefer blocking the orchestrator pane with an external watcher process instead
of making the main agent manually poll. The standard keepalive is `watch_workers.py --use-herdr-wait --pane ...`
for known worker panes; it waits outside the model loop, archives output if requested, and wakes the main pane
only on a state transition. If there is no worker pane to watch, use a single long `sleep` as a fallback keepalive
rather than repeated short sleeps or manual status checks.

Preferred pattern after spawning workers:

```bash
scripts/watch_workers.py \
  --orchestrator-pane <main-pane-id> \
  --pane <worker-pane-id> \
  --use-herdr-wait \
  --once \
  --archive-session <session-name>
```

Fallback pattern when the goal only needs to keep the main process alive and no Herdr worker is available:

```bash
sleep 1800
```

## Collection

Collector is cold audit. Do not use it as the normal handoff mechanism. After a worker finishes, collect visible
pane output only when you need failure evidence, an audit trail, or harness reflection data:

```bash
.codex/skills/herdr-orchestrator/scripts/collect_worker.py \
  --pane w123-2 \
  --session issue-114-tests \
  --role backend-cache-tests \
  --close
```

The collector writes under `agent-runs/<session>/`:

- `<prefix>.final.txt` or `<prefix>.snapshot.txt`: unwrapped text capture
- `<prefix>.final.ansi` or `<prefix>.snapshot.ansi`: ANSI capture for UI debugging
- `<prefix>.run.json`: pane metadata, collection kind, completion fields, artifact paths, and postflight git state
- `<prefix>.result.json`: compact per-worker completion result for machine-readable summaries

For normal orchestration, read the worker handoff and structured events, not captured transcript text. Review
captured output only when a worker blocks, progress validation fails, CI fails, or the user asks for audit.
By default, collection expects the final non-empty line to be exactly `DONE <role>` when `--role` is set.
Pass `--expected-done-line` to validate a different contract or `--collection-kind snapshot` for interim
captures. The metadata includes `expected_done_line`, `done_line_seen`, `completion_kind`, and
`completion_status`; treat `completion_status: incomplete` as a prompt-contract failure even if the transcript
contains the expected line earlier.

Collection also captures a compact handoff summary when `--handoff-path` is provided, and a postflight git
dirty-state snapshot by default:

```bash
scripts/collect_worker.py \
  --pane w123-2 \
  --session issue-114-tests \
  --role backend-cache-tests \
  --allowed-path backend/database.py \
  --allowed-path backend/test_submit_flow.py
```

Use `--no-postflight-git` only when the collection target is not a git worktree. `allowed_path` values are
path prefixes or shell-style globs; changed files outside them are reported in `outside_allowed_paths`.

Collect by the exact `pane_id` reported by `spawn_worker.py`, the watcher notification, or the pane JSONL
file. Do not collect by visual position or pane number after closing another worker: terminal multiplexers can
renumber or relayout panes after close. If you need to close finished workers in parallel runs, collect one
exact pane id, close it, then re-read the next exact pane id from the watcher output or pane file before the
next collection command.

## Reflection

At the end of a flow, spawn a reflector worker to inspect structured events first and archived panes only when
needed to summarize harness problems:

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
- Authority: whether the worker may edit files, run tests, or only inspect. Prefer `--sandbox read-only` for researcher, verifier, reviewer, and reflector roles.
- Environment: repo-required validation commands, usually containerized.
- Boundaries: files or domains that must not be touched.
- Output contract: finish with `DONE <worker-name>` and list commands, results, changed files, and blockers.

### Large Artifact Transfer Prompts

When a worker is asked to move large local or WSL artifacts to a remote SSH host, prefer a resumable dry-run
first and keep destructive or persistent remote writes out of the harness unless the user explicitly approves
the exact source and destination.

- Default to `rsync -aP --partial --append-verify --info=progress2 --dry-run -e ssh <source>/ <host>:<dest>/`
  for directory trees or rerunnable dataset uploads. Add `--bwlimit=<KiB/s>` when the transfer must avoid
  saturating shared links, and add compression only for text-like or sparse data after checking CPU/network
  tradeoffs.
- Use `scp -r -l <Kbit/s>` or `sftp -b <batchfile> -l <Kbit/s>` only for simple one-shot copies where restart
  cost is acceptable. These are easy to operate but weaker for large interrupted transfers.
- Use `tar -cf - <source> | ssh <host> 'tar -xf - -C <dest>'` only when preserving a stream is more useful than
  resumability, such as many tiny files on a fast stable link. Add `-z` or `--zstd` only when compression is
  expected to reduce elapsed time rather than shift the bottleneck to CPU.
- Never benchmark with real datasets from an orchestrator prompt. If a transfer test is needed, use tiny
  temporary files and clean up only those explicitly created for the test.

## Reporting

Report as orchestrator:

- Worker name and status.
- What changed, if edits were permitted.
- Validation evidence with exact commands.
- Findings, disagreements, or residual risks.
- User confirmations needed before commit, push, merge, frontend submission, or issue closure.
