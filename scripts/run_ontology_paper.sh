#!/usr/bin/env bash
# The paper's ontology runs (configs/ontology_paper.json), one after the other, in a tmux session
# with caffeinate keeping the Mac awake.
#
#   scripts/run_ontology_paper.sh             # the default runs: ncit-doid, then neoplas
#   scripts/run_ontology_paper.sh anatomy     # one run (Anatomy is the appendix run)
#   scripts/run_ontology_paper.sh ncit-doid-no-demos neoplas-no-demos   # the no-examples ablation
#   scripts/run_ontology_paper.sh anatomy-no-demos                      # the same ablation on Anatomy
#   scripts/run_ontology_paper.sh ncit-doid-2024 neoplas-2024           # the Bio-ML 2024 edition
#   tmux attach -t kgontopaper                # watch; detach again with Ctrl-b d
#
# Starts Ollama in its own tmux window when it is not already running (4 parallel requests,
# model kept loaded). Embeddings and LLM answers are cached in .cache/, so starting a run again
# resumes it. Each run writes <results>/run_info.<run>.json (code version, Ollama model digest,
# packages, times); the log is <results>/paper_runs.log.
set -euo pipefail
cd "$(dirname "$0")/.."
# kgmatch's own venv (requirements.txt); the earlier runs used ../kgsemembed/venv, which has the same
# pinned versions and gives identical embeddings
DEFAULT_PY="$PWD/venv/bin/python"; [ -x "$DEFAULT_PY" ] || DEFAULT_PY="$PWD/../kgsemembed/venv/bin/python"
PY="${KGMATCH_PYTHON:-$DEFAULT_PY}"
SESSION="${KGMATCH_TMUX_SESSION:-kgontopaper}"
OUT=$("$PY" -c "import json; print(json.load(open('configs/ontology_paper.json'))['results'])")
mkdir -p "$OUT"

tmux has-session -t "$SESSION" 2>/dev/null || tmux new-session -d -s "$SESSION" -n shell -c "$PWD"
if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
  tmux new-window -d -t "$SESSION" -n ollama -c "$PWD" \
    "OLLAMA_NUM_PARALLEL=4 OLLAMA_KEEP_ALIVE=-1 caffeinate -ims ollama serve 2>&1 | tee -a $OUT/ollama_serve.log"
  for _ in $(seq 60); do curl -sf http://localhost:11434/api/tags >/dev/null && break; sleep 2; done
  curl -sf http://localhost:11434/api/tags >/dev/null || { echo "Ollama did not start; see $OUT/ollama_serve.log"; exit 1; }
fi
tmux new-window -d -t "$SESSION" -n run -c "$PWD" \
  "caffeinate -ims $PY -u scripts/ontology_paper.py $* 2>&1 | tee -a $OUT/paper_runs.log; exec \$SHELL"
echo "Started in tmux session '$SESSION' (log: $OUT/paper_runs.log). Watch with: tmux attach -t $SESSION"
