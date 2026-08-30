# Mission protocol

Use these forms when the selected command mode is a mission order. They carry intent, delegated authority, and feedback in the worker's native session; they are not separate records or files.

## MISSION

Use for the initial dispatch:

```text
MISSION: <short outcome or decision>

Purpose:
<why this matters and the higher effort it serves>

End state:
<observable conditions that mean the mission is complete>

Essential effects:
- <a few effects that must hold regardless of the chosen approach>

Guidance:
- Priority: <what wins when effects trade off>
- Risk: <risk the worker may accept and risk reserved to the parent>
- Report: <changed fact or assumption requiring a SITREP>

Authority:
- Owns: <decisions delegated to the worker>
- Escalates: <reserved decisions that require the worker to stop>
- Preserves: <scope, safety, and architecture invariants>

Support (when needed):
<permissions, tools, or resources needed to exercise delegated authority>

Pointers:
- <issue, spec, ADR, CONTEXT, or fixed diff>

Handoff:
<checkpoint, commit, read-only decision, or other expected result>

Begin with a one- or two-sentence BACKBRIEF, then continue without waiting.
```

Pointers name existing sources of truth. Do not copy their contents into the mission. Include only guidance and support that change the worker's decisions. If the worker lacks a required capability, narrow the mission or select another worker; authorization prose cannot substitute for permissions, tools, or competence.

## BACKBRIEF

Give an operational interpretation, not a paraphrase. State the result you intend to create, the first material assumption or uncertainty you will test, where you will exercise judgment, and what would trigger a `SITREP` or escalation. Surface contradictory sources or missing capability. Continue immediately unless responsible execution cannot begin.

## SITREP

Use when evidence materially changes the parent's situation picture while the purpose and end state remain viable:

```text
SITREP: <changed fact or invalidated assumption>
Impact: <effect on the end state, risk, or current approach>
Action: <adaptation being taken within delegated authority>
```

Continue without waiting when the adaptation remains within delegated authority and risk bounds. If it implicates a reserved decision, stop with `status: decision_required`. If the end state cannot be achieved within current authority or conditions, stop with `status: blocked`.

## FRAGO

The parent uses a `FRAGO` to change only guidance, authority, essential effects, or scope in response to feedback. State `Intent unchanged` when the purpose and end state still hold. Do not repeat the original mission. Reuse the same pane and native session. A changed purpose or end state is a new `MISSION`.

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
