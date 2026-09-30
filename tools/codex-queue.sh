#!/bin/bash
# Codex task queue for MARTIN OS (see docs/AGENTIC-PLAN.md, docs/CODEX-BRIEF.md).
#
# Task files: ~/.local/share/martin/codex-queue/tasks/NN-name.md  (oldest name first)
# Each runs as `codex exec` in its own worktree ~/src/martin-wt/<name> on branch
# codex/<name>, with the brief prepended. Up to $PAR tasks at once. Finished tasks move
# to done/; a usage-limit failure puts the task back and waits 30 min. Logs: logs/.
#
#   systemd-run --user --unit=martin-codex-queue tools/codex-queue.sh   (survives the shell)
set -u
REPO=$HOME/src/martin
Q=$HOME/.local/share/martin/codex-queue
WT=$HOME/src/martin-wt
PAR=${PAR:-2}
CODEX=$(command -v codex || echo "$HOME/.local/share/mise/installs/codex/latest/bin/codex")
mkdir -p "$Q/tasks" "$Q/done" "$Q/running" "$Q/logs" "$WT" "$HOME/.local/share/martin/models"

run_one() {
    local task=$1 name
    name=$(basename "$task" .md); name=${name#[0-9][0-9]-}
    local dir=$WT/$name log=$Q/logs/$name
    if [ ! -d "$dir" ]; then
        git -C "$REPO" worktree add -q -b "codex/$name" "$dir" martin-os 2>/dev/null \
            || git -C "$REPO" worktree add -q "$dir" "codex/$name"
    fi
    echo "$(date '+%F %T') start $name" >> "$Q/queue.log"
    { cat "$REPO/docs/CODEX-BRIEF.md"; echo; echo "---"; echo; cat "$task"; } > "$log.prompt.md"
    "$CODEX" exec -C "$dir" -s workspace-write \
        -c sandbox_workspace_write.network_access=true \
        --add-dir "$REPO/.git" --add-dir "$HOME/.local/share/martin/models" \
        -o "$log.last.md" --json - < "$log.prompt.md" > "$log.jsonl" 2> "$log.err"
    local rc=$?
    if grep -qiE "usage limit|rate limit|try again (in|at)|quota" "$log.err" "$log.last.md" 2>/dev/null \
            && ! git -C "$dir" log --oneline martin-os..HEAD | grep -q .; then
        echo "$(date '+%F %T') limit $name (rc $rc): back in the queue" >> "$Q/queue.log"
        mv "$task" "$Q/tasks/"
        sleep 1800
        return
    fi
    echo "$(date '+%F %T') done $name (rc $rc, $(git -C "$dir" log --oneline martin-os..HEAD | wc -l) commits)" >> "$Q/queue.log"
    mv "$task" "$Q/done/"
}

while true; do
    while [ "$(jobs -rp | wc -l)" -lt "$PAR" ]; do
        next=$(ls "$Q/tasks"/*.md 2>/dev/null | sort | head -1)
        [ -z "$next" ] && break
        mv "$next" "$Q/running/" && run_one "$Q/running/$(basename "$next")" &
        sleep 2
    done
    sleep 20
done
