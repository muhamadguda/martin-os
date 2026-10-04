#!/bin/bash
# Turn on "undo that": add MARTIN's checkpoint hook to his brain's settings.
# Run it yourself (it edits ~/Martin/.claude/settings.json, which MARTIN's own tooling won't):
#   ~/src/martin/tools/install-undo-hook.sh          # add (idempotent; backs up first)
#   ~/src/martin/tools/install-undo-hook.sh --remove
set -e
F="$HOME/Martin/.claude/settings.json"
cp "$F" "$F.pre-undo" 2>/dev/null || true
python3 - "$F" "${1:-}" <<'PY'
import json, sys
f, mode = sys.argv[1], sys.argv[2]
d = json.load(open(f))
pre = d.setdefault("hooks", {}).setdefault("PreToolUse", [])
cmd = "/home/guda/.local/bin/martin checkpoint-hook"
pre[:] = [e for e in pre if not any(h.get("command") == cmd for h in e.get("hooks", []))]
if mode != "--remove":
    pre.append({"matcher": "Write|Edit|MultiEdit|NotebookEdit|Bash",
                "hooks": [{"type": "command", "command": cmd, "timeout": 10}]})
json.dump(d, open(f, "w"), indent=2)
print("undo hook " + ("removed" if mode == "--remove" else "installed") + " in " + f)
PY
