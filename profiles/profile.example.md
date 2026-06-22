# Operator Profile Example

Copy this file to `profiles/profile.md` for local use. Do not commit the local profile.

Profile rules are preferences, not protocol. User instructions and `SKILL.md` invariants win.

## Routing

- implementation:
  - preferred: `<agent/profile>`
  - fallback: `<agent/profile>`
  - notes: Good for bulk edits, exploration, or broad decomposition.

- review_verify:
  - preferred: `<agent/profile>`
  - fallback: `<agent/profile>`
  - notes: Must be independent from the implementation worker.

## Cost

- conserve: `<agent/profile>`
- spend: `<agent/profile>`
- notes: Adjust this when quota, subscription, or latency changes.

## Risk

- allow_worker_git_write: false
- high_risk_changes_require_extra_review: true
- frontend_changes_require_visual_verification: true

## Local Notes

Keep private habits, model choices, and quota notes in `profiles/profile.md`.
