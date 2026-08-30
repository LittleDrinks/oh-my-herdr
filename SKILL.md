---
name: oh-my-herdr
description: Run mission-driven top-level CLI workers in dedicated Herdr tabs with explicit profiles, native session handoff, and single-flight waits.
---

Use `$herdr` for global orchestration.

Use **mission command** through **disciplined initiative**. Command sets intent and allocates authority; control is feedback about effects, not continuous tactical direction. The parent retains purpose, desired end state, priorities, risk bounds, reserved decisions, and accountability, and pairs responsibility with the context, permissions, and support needed to act. The worker owns execution: investigate, choose tactics, adapt when instructions no longer fit the situation, and report evidence that challenges the mission's assumptions. Judge initiative against intent, risk, and the evidence available at the time, not conformity to the parent's preferred route or outcome alone. The parent intervenes only when feedback shows that intent, risk bounds, reserved decisions, or the end state are at stake.

Choose the command mode by task character and demonstrated capability. Use a mission order when judgment and adaptation matter. Use exact steps for a confirmed finding, procedural work, or work requiring uniformity. Treat a named workflow as a complete tactical contract and invoke it only when its full lifecycle and handoff match the mission.

1. Require one explicit profile (`codex`, `kimi`, or `pi`). If absent, ask; do not substitute another CLI. Read only `profiles/<profile>.md` before starting that agent.
2. Refresh `herdr workspace list`. Agent slots are always new tabs: run `herdr tab create --workspace <workspace-id> --cwd <repo-path> --label <agent-name> --no-focus` and parse its root pane.
3. Follow the selected profile to start the top-level worker interactively and capture its native session handoff. For a mission order, read [`references/mission-protocol.md`](references/mission-protocol.md) and use its `MISSION`, `BACKBRIEF`, `SITREP`, `FRAGO`, and `RESULT` forms. Dispatch with `herdr agent prompt <pane-id> "<task>"`. Herdr manages top-level worker tabs; workers may delegate internally through their CLI-native mechanism, but must not use Herdr for secondary delegation.
4. Refresh the live list and confirm the pane. Use a **single-flight Herdr wait**. When none is in flight, run `herdr agent wait <pane-id>` once, without `--until` or `--timeout`, and retain the execution handle returned by the calling tool. Continue the same handle if it yields or moves to the background; reads and status checks do not replace it. Codex `collaboration.wait_agent` waits only Codex-native delegates and cannot observe a Herdr wait. If the handle is unavailable but a matching background wait is live, monitor that process instead of starting another. This step completes only when the active wait exits after `idle`, `done`, or `blocked`, or intervention is required. Stay silent while the worker is healthy.
5. After the Herdr wait exits, read any `SITREP`s and the worker's latest `RESULT`. Treat them as updates to the parent's situation picture, not merely compliance reports. Route `complete` with its evidence and limits; route `decision_required` with the reserved decision question and evidence; route `blocked` with the blocking evidence. Changed guidance within the same purpose and end state is sent as a `FRAGO` to the same pane and native session. A changed purpose or end state starts a new mission in a new tab.

Pane IDs are transport handles; a profile's native session ID is the durable handoff. Retain that ID in the parent session and report it before closing the tab. Do not create an `oh-my-herdr` run ID, transcript store, manifest, or implicit export directory.

When a profile-specific failure is fixed and verified, re-read that profile from disk and append one concise entry under `## Verified pitfalls` with symptom, cause, fix, and verification. Preserve existing entries; record no guesses.
