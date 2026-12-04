#!/usr/bin/env bash
# Start a local OpenAI-compatible model server for translaterules.
set -euo pipefail
MODEL="${MODEL:-/home/prab/.local/share/translaterules/models/qwen2.5-3b-instruct-q4_k_m.gguf}"
PORT="${PORT:-8080}"
CTX="${CTX:-8192}"
NGl="${NGL:-20}"
exec llama-server --model "$MODEL" --port "$PORT" --ctx-size "$CTX" -np 1 -ngl "$NGl" --threads 8