#!/usr/bin/env bash
# Full OAEI KG-track run in a tmux session, with caffeinate keeping the Mac awake.
#
#   scripts/run_kgtrack.sh [extra kgmatch.kgtrack options]
#   tmux attach -t kgtrack      # watch the run; detach again with Ctrl-b d
#
# Starts Ollama in its own tmux window when it is not already running (4 parallel
# requests, model kept loaded), then runs every stage. Finished pair states, embeddings
# and LLM answers are reused, so running the script again resumes an interrupted run.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${KGMATCH_PYTHON:-$PWD/../kgcandgen/venv/bin/python}"
OUT="${KGMATCH_OUT:-results/kgtrack}"
SESSION="${KGMATCH_TMUX_SESSION:-kgtrack}"
mkdir -p "$OUT"

tmux has-session -t "$SESSION" 2>/dev/null || tmux new-session -d -s "$SESSION" -n shell -c "$PWD"
if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
  tmux new-window -d -t "$SESSION" -n ollama -c "$PWD" \
    "OLLAMA_NUM_PARALLEL=4 OLLAMA_KEEP_ALIVE=-1 caffeinate -ims ollama serve 2>&1 | tee -a $OUT/ollama_serve.log"
  for _ in $(seq 60); do curl -sf http://localhost:11434/api/tags >/dev/null && break; sleep 2; done
  curl -sf http://localhost:11434/api/tags >/dev/null || { echo "Ollama did not start; see $OUT/ollama_serve.log"; exit 1; }
fi
tmux new-window -d -t "$SESSION" -n run -c "$PWD" \
  "caffeinate -ims $PY -m kgmatch.kgtrack --stage all --out $OUT $* 2>&1 | tee -a $OUT/run.log; exec \$SHELL"
echo "Started in tmux session '$SESSION' (log: $OUT/run.log). Watch with: tmux attach -t $SESSION"
