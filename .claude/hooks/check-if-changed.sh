#!/bin/sh
set -eu
cd "$CLAUDE_PROJECT_DIR"
git_dir=$(git rev-parse --git-dir)
tree_id() {
    rm -f "$git_dir/claude-hook-index"
    GIT_INDEX_FILE="$git_dir/claude-hook-index" git add -A
    GIT_INDEX_FILE="$git_dir/claude-hook-index" git write-tree
    rm -f "$git_dir/claude-hook-index"
}
case "$1" in
    snapshot)
        git config core.hooksPath .githooks
        tree_id > "$git_dir/claude-turn-start"
        ;;
    check)
        event=$(cat)
        if [ "$(tree_id)" = "$(cat "$git_dir/claude-turn-start" 2>/dev/null)" ]; then
            exit 0
        fi
        if uv run --locked python check.py > "$git_dir/claude-check.log" 2>&1; then
            exit 0
        fi
        case "$event" in
            *'"stop_hook_active":true'* | *'"stop_hook_active": true'* | *'"loop_count":'[1-9]*)
                echo '{"systemMessage": "check.py is still red after the agent finished. Read its last message before committing."}'
                exit 0
                ;;
        esac
        {
            echo "check.py fails. Fix the code it points at, then stop."
            echo "If the only fix is a guardrail change, do not make it: stop and tell the human which check fails and why."
            tail -c 6000 "$git_dir/claude-check.log"
        } > "$git_dir/claude-check.reason"
        uv run --locked python -c 'import json, sys; print(json.dumps({"decision": "block", "reason": open(sys.argv[1]).read()}))' "$git_dir/claude-check.reason"
        ;;
esac
