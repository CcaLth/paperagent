#!/bin/zsh
set -e
cd "${0:A:h}/.."
.venv/bin/python tests/live.py > /private/tmp/pa-rag-check.log 2>&1 &
child=$!
trap 'kill "$child" 2>/dev/null || true' EXIT
export NODE_PATH="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules"
export PAPER_PORT=18767
node tests/browser.cjs
node tests/chat.cjs
node tests/flow.cjs

node tests/research.cjs

node tests/visuals.cjs
node tests/history.cjs
node tests/purge.cjs
