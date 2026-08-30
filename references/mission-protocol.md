# Mission protocol

These are message forms for carrying the strategic and tactical ownership defined in `SKILL.md`. They are messages in the worker's native session, not separate records or files.

## MISSION

Use for the initial dispatch:

```text
MISSION: <short outcome or decision>

Purpose:
<why this matters>

End state:
<observable conditions that mean the mission is complete>

Key tasks:
- <a few invariant effects, not prescribed implementation steps>

Authority:
- Owns: <decisions delegated to the worker>
- Escalates: <decisions reserved for the parent>
- Preserves: <scope, safety, and architecture invariants>

Pointers:
- <issue, spec, ADR, CONTEXT, or fixed diff>

Handoff:
<checkpoint, commit, read-only decision, or other expected result>

Begin with a one- or two-sentence BACKBRIEF, then continue without waiting.
```

Pointers name existing sources of truth. Do not copy their contents into the mission.

## BACKBRIEF

Restate the purpose, end state, owned decisions, and escalation boundary. Continue immediately. The parent corrects only a material misunderstanding.

## FRAGO

Send only facts, decisions, findings, or scope that changed after the `MISSION`. State `Intent unchanged` when the purpose and end state still hold. Reuse the same pane and native session. A changed purpose or end state is a new `MISSION`.

For rereview, pin the fixing delta and previous findings. Reopen broader scope only when the delta introduced a new blocker.

## RESULT

```text
RESULT
status: complete | decision_required | blocked
end_state_met: true | false
evidence: <checkpoint, tests, or review decision>
decision_required: <precise question and evidence, or none>
followups: <non-blocking work, or none>
```

`RESULT` is a routing handoff retained in the worker's native session. It is not an `oh-my-herdr` run record.
