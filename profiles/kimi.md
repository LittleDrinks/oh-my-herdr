# Kimi profile

Always start the top-level worker interactively with yolo enabled:

`herdr agent start <agent-name> --kind kimi --pane <pane-id> -- --yolo`

## Verified pitfalls

- `Trust this folder?` on first launch -> folder trust is unset -> select `Trust this folder` before the mission -> Kimi says it remembers that folder, so later launches do not ask.
- `--model k3-256` -> the local config registers `kimi-code/k3-256k`, not `k3-256` -> do not create an alias; use an explicitly configured model or escalate the selection -> verified by Kimi startup and `kimi provider list`.
- A prompt sent to a working pane remains a draft -> Kimi queues mid-turn input -> send `ctrl+s` after `herdr agent prompt` to dispatch it immediately -> verified by the highlighted FRAGO draft.
