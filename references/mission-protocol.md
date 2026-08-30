# Mission protocol

Use these forms when the selected command mode is a mission order. They carry intent, delegated authority, and turn-boundary feedback in the worker's native session; they are not separate records or files. Herdr is not a streaming command channel: a message that requires parent action ends the worker's current turn.

## MISSION

Use for the initial dispatch:

```text
MISSION: <short outcome or decision>

Purpose:
<why this matters and the user or higher intent it serves>

End state:
<observable conditions that mean the mission is complete>

Essential effects:
- <a few effects that must hold regardless of the chosen approach>

Guidance:
- Priority: <what wins when effects trade off>
- Risk: <risk the worker may accept and risk reserved to the parent>
- Report: <changed fact or assumption that must end the turn with a SITREP>

Authority:
- Owns: <decisions delegated to the worker>
- Escalates: <decisions reserved to the parent or higher authority that require the worker to stop>
- Preserves: <scope, safety, and architecture invariants>

Support (when needed):
<permissions, tools, or resources needed to exercise delegated authority>

Pointers:
- <issue, spec, ADR, CONTEXT, or fixed diff>

Handoff:
<checkpoint, commit, read-only decision, or other expected result>

Begin with a one- or two-sentence BACKBRIEF. Continue unless the mission says BACKBRIEF ONLY.
```

Pointers name existing sources of truth. Do not copy their contents into the mission. Include only guidance and support that change the worker's decisions. If the worker lacks a required capability, narrow the mission or select another worker; authorization prose cannot substitute for permissions, tools, or competence.

## BACKBRIEF

Give an operational interpretation, not a paraphrase. State the result you intend to create, the first material assumption or uncertainty you will test, where you will exercise judgment, and what would trigger a `SITREP` or escalation. Surface contradictory sources or missing capability.

By default, a `BACKBRIEF` is the worker's pre-action self-check, not evidence that the parent confirmed shared understanding; continue immediately unless responsible execution cannot begin. The parent uses `BACKBRIEF ONLY` as a deliberate control measure when ambiguity, irreversible risk, or unproven capability makes correction worth the delay. In that mode, end the turn after the backbrief and wait for a `FRAGO`.

## SITREP

Use only when the mission's `Guidance.Report` condition occurs while the purpose and end state remain viable and no terminal `RESULT` condition applies. A `SITREP` is turn-boundary feedback, not streamed status: output it and end the current turn.

```text
SITREP: <changed fact or invalidated assumption>
Impact: <effect on the end state, risk, or current approach>
Recommendation: <next action within the current intent and authority>
```

When an adaptation remains within delegated authority and risk bounds and no `Report` condition occurs, continue without a `SITREP` and record the material change under `RESULT.adaptations`. A reserved decision returns `status: decision_required`, and inability to achieve the end state within current authority or conditions returns `status: blocked`; use those terminal results instead of a `SITREP`.

## FRAGO

The parent uses a `FRAGO` to confirm execution after `BACKBRIEF ONLY` or to change only guidance, authority, essential effects, or scope in response to feedback. State `Intent unchanged` when the purpose and end state still hold. Do not repeat the original mission. Reuse the same pane and native session. A changed purpose or end state is a new `MISSION` only when it remains nested in higher intent and authority; otherwise return the decision upward.

For rereview, pin the fixing delta and previous findings. Reopen broader scope only when the delta introduced a new blocker.

## RESULT

```text
RESULT
status: complete | decision_required | blocked
end_state_met: true | false
evidence: <checkpoint, tests, or review decision>
adaptations: <material departures from the initial route and why, or none>
limits: <contrary evidence, unverified assumptions, or none>
decision_required: <precise question and evidence, or none>
followups: <non-blocking work, or none>
```

`RESULT` is an evidence-bearing worker assessment and routing handoff, not independent verification or integration approval. It remains in the worker's native session and is not an `oh-my-herdr` run record.

The status fields are invariants, not independent claims:

- `complete` is valid only when `end_state_met: true` and the evidence supports the end state.
- `decision_required` requires `end_state_met: false`, a precise reserved decision, and its evidence.
- `blocked` requires `end_state_met: false` and evidence that the end state cannot be reached within current authority or conditions.
- `followups` are non-blocking; work required for the end state cannot be deferred there.

A missing or contradictory `RESULT` is invalid. The parent asks the same native session to return only a corrected result instead of inferring completion from finished steps.
