#!/bin/sh
cd "$CLAUDE_PROJECT_DIR" && uv run --locked python tools/protect.py || exit 2
