#!/usr/bin/env bash
# The paper's KG-track runs (configs/kgtrack_paper.json), one after the other, in a tmux session
# with caffeinate keeping the Mac awake.
#
#   scripts/run_kgtrack_paper.sh              # every run in the config: split, then held-out
#   scripts/run_kgtrack_paper.sh held-out     # one run
#   tmux attach -t kgpaper                    # watch; detach again with Ctrl-b d
#
# Starts Ollama in its own tmux window when it is not already running (4 parallel requests,
# model kept loaded). Pair states, embeddings and LLM answers are cached, so starting a run
# again resumes it. Each run writes <out>/run_info.<run>.json (code version, Ollama model
# digest, packages, times); the log is <out>/paper_runs.log.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${KGMATCH_PYTHON:-$PWD/../kgcandgen/venv/bin/python}"
SESSION="${KGMATCH_TMUX_SESSION:-kgpaper}"
OUT=$("$PY" -c "import json; a = json.load(open('configs/kgtrack_paper.json'))['common_args']; print(a[a.index('--out') + 1])")
mkdir -p "$OUT"

tmux has-session -t "$SESSION" 2>/dev/null || tmux new-session -d -s "$SESSION" -n shell -c "$PWD"
if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
  tmux new-window -d -t "$SESSION" -n ollama -c "$PWD" \
    "OLLAMA_NUM_PARALLEL=4 OLLAMA_KEEP_ALIVE=-1 caffeinate -ims ollama serve 2>&1 | tee -a $OUT/ollama_serve.log"
  for _ in $(seq 60); do curl -sf http://localhost:11434/api/tags >/dev/null && break; sleep 2; done
  curl -sf http://localhost:11434/api/tags >/dev/null || { echo "Ollama did not start; see $OUT/ollama_serve.log"; exit 1; }
fi
tmux new-window -d -t "$SESSION" -n run -c "$PWD" \
  "caffeinate -ims $PY -u scripts/kgtrack_paper.py $* 2>&1 | tee -a $OUT/paper_runs.log; exec \$SHELL"
echo "Started in tmux session '$SESSION' (log: $OUT/paper_runs.log). Watch with: tmux attach -t $SESSION"
