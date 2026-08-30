---
name: oh-my-herdr
description: Run mission-driven top-level CLI workers in dedicated Herdr tabs with explicit profiles, native session handoff, and single-flight waits.
---

Use `$herdr` for global orchestration.

1. Require one explicit profile (`codex`, `kimi`, or `pi`). If absent, ask; do not substitute another CLI. Read only `profiles/<profile>.md` before starting that agent.
2. Refresh `herdr workspace list`. Agent slots are always new tabs: run `herdr tab create --workspace <workspace-id> --cwd <repo-path> --label <agent-name> --no-focus` and parse its root pane.
3. Use **disciplined initiative**. The parent owns strategic intent: purpose, end state, non-negotiable effects, authority boundaries, source-of-truth pointers, and handoff. The worker owns tactical execution: investigation, implementation shape, sequencing, and focused verification. Increase tactical prescription as uncertainty narrows; confirmed findings and mechanical work may receive exact steps. Treat a named workflow as a complete tactical contract and invoke it only when its full lifecycle and handoff match the mission. Read [`references/mission-protocol.md`](references/mission-protocol.md) for the `MISSION`, `BACKBRIEF`, `FRAGO`, and `RESULT` message forms.
4. Follow the selected profile to start the top-level worker interactively and capture its native session handoff. Dispatch with `herdr agent prompt <pane-id> "<task>"`. Herdr manages top-level worker tabs; workers may delegate internally through their CLI-native mechanism, but must not use Herdr for secondary delegation.
5. Refresh the live list and confirm the pane. Use a **single-flight Herdr wait**. When none is in flight, run `herdr agent wait <pane-id>` once, without `--until` or `--timeout`, and retain the execution handle returned by the calling tool. Continue the same handle if it yields or moves to the background; reads and status checks do not replace it. Codex `collaboration.wait_agent` waits only Codex-native delegates and cannot observe a Herdr wait. If the handle is unavailable but a matching background wait is live, monitor that process instead of starting another. This step completes only when the active wait exits after `idle`, `done`, or `blocked`, or intervention is required. Stay silent while the worker is healthy.
6. After the Herdr wait exits, read the worker's `RESULT` and route it: `complete` returns its evidence to the parent; `decision_required` returns the reserved decision question and evidence; `blocked` returns the blocking evidence. Changed circumstances within the same strategic intent are sent as a `FRAGO` to the same pane and native session. A changed purpose or end state starts a new mission in a new tab.

Pane IDs are transport handles; a profile's native session ID is the durable handoff. Retain that ID in the parent session and report it before closing the tab. Do not create an `oh-my-herdr` run ID, transcript store, manifest, or implicit export directory.

When a profile-specific failure is fixed and verified, re-read that profile from disk and append one concise entry under `## Verified pitfalls` with symptom, cause, fix, and verification. Preserve existing entries; record no guesses.
