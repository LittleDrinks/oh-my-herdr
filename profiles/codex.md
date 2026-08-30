# Codex profile

Start the top-level worker interactively:

`herdr agent start <agent-name> --kind codex --pane <pane-id>`

A fresh `/tmp` workspace may stop for a permission prompt. Read the pane, resolve the prompt with `herdr agent send-keys <pane-id> <approved-key>`, then resume the same task. Use `--add-dir <exact-needed-dir>` for a known extra directory. Internal delegation stays inside Codex.

## Verified pitfalls
