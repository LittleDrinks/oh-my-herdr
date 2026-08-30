---
name: oh-my-herdr
description: Run mission-driven top-level CLI workers in dedicated Herdr tabs with explicit profiles, native session handoff, and single-flight waits.
---

Use `$herdr` for global orchestration.

Use **mission command** through **disciplined initiative**. Command sets intent and allocates authority; control is feedback about effects, not continuous tactical direction. Intent is **nested**: the parent translates the user's or higher mission's intent and may delegate only authority it holds; a purpose, end-state, or authority change beyond those bounds returns upward as a decision. Within those bounds, the parent retains purpose, desired end state, priorities, risk bounds, reserved decisions, and accountability, and pairs responsibility with the context, permissions, and support needed to act. The worker owns execution: investigate, choose tactics, adapt when instructions no longer fit the situation, and report evidence that challenges the mission's assumptions. Judge initiative against intent, risk, and the evidence available at the time, not conformity to the parent's preferred route or outcome alone. The parent intervenes only when feedback shows that intent, risk bounds, reserved decisions, or the end state are at stake.

Choose the command mode by task character and demonstrated capability. Use a mission order when judgment and adaptation matter. Use exact steps for a confirmed finding, procedural work, or work requiring uniformity. Treat a named workflow as a complete tactical contract and invoke it only when its full lifecycle and handoff match the mission.

1. Require one explicit profile (`codex`, `kimi`, or `pi`). If absent, ask; do not substitute another CLI. Read only `profiles/<profile>.md` before starting that agent.
2. Refresh `herdr workspace list`. Agent slots are always new tabs: run `herdr tab create --workspace <workspace-id> --cwd <repo-path> --label <agent-name> --no-focus` and parse its root pane.
3. Follow the selected profile to start the top-level worker interactively and capture its native session handoff. For a mission order, read [`references/mission-protocol.md`](references/mission-protocol.md) and use its `MISSION`, `BACKBRIEF`, `SITREP`, `FRAGO`, and `RESULT` forms. Refresh the live list and confirm the target is settled and not transport-blocked. Pass the task as one shell argument containing literal newlines. For multiline text, use a quoted heredoc with a delimiter absent from the task so shell syntax in the prompt remains literal:

```bash
oh_my_herdr_prompt="$(cat <<'OH_MY_HERDR_PROMPT'
<multiline task>
OH_MY_HERDR_PROMPT
)"
herdr agent prompt <pane-id> "$oh_my_herdr_prompt" --wait
```

Put real line breaks inside the heredoc; `\n` inside ordinary shell quotes is literal text. Submit and wait atomically without `--until` or `--timeout`. Herdr manages top-level worker tabs; workers may delegate internally through their CLI-native mechanism, but must not use Herdr for secondary delegation.

4. Treat that submission as a **single-flight turn**. Retain the execution handle returned by the calling tool and continue the same handle if it yields or moves to the background; reads and status checks do not replace it. Do not start a standalone wait for the same submission. Codex `collaboration.wait_agent` waits only Codex-native delegates and cannot observe a Herdr wait. If the handle is unavailable but a matching background prompt or wait is live, monitor that process instead of starting another. Stay silent while the worker is healthy.
5. Keep transport state and mission state separate. A Herdr lifecycle `blocked` is transport state, not a mission `RESULT`; interpret and handle it through `$herdr` and the selected profile before taking action. On `idle` or `done`, read the worker's latest complete output. Route `BACKBRIEF ONLY` and `SITREP` as turn-boundary feedback. Accept `status: complete` only with `end_state_met: true` and supporting evidence; route `decision_required` with its precise question and evidence, and `blocked` with its blocking evidence. When a terminal response is expected, ask the same session for only a corrected `RESULT` if it is missing or contradictory.
6. Send confirmation or changed guidance within the same purpose and end state as a `FRAGO` to the same pane and native session, using the same atomic submission and wait. A changed purpose or end state starts a new mission in a new tab only when it remains within the parent's higher intent and authority; otherwise return the decision upward.

Pane IDs are transport handles; a profile's native session ID is the durable handoff. Retain that ID in the parent session and report it before closing the tab. Do not create an `oh-my-herdr` run ID, transcript store, manifest, or implicit export directory.

When a profile-specific failure is fixed and verified, re-read that profile from disk and append one concise entry under `## Verified pitfalls` with symptom, cause, fix, and verification. Preserve existing entries; record no guesses.
