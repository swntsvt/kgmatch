#!/bin/zsh
# Rerun of the LLM steps that stopped on 2026-12-05 02:23 (Ollama 0.40.19 cannot load gemma4; see
# plan.md, execution notes), on the Ollama 0.40.16 build in ~/ollama-0.40.16. Waits for
# engine_check.py, then R3 router-off -> R5(b) -> R4; each step checks the server version first and
# ends its log with "<STEP> EXIT <code>". Run under caffeinate in tmux.
cd /Users/kiran/Documents/workspace_python/kgmatch || exit 1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
R=results/review_runs
PY=venv/bin/python

check() {
  local v
  v=$(curl -s localhost:11434/api/version)
  [[ $v == *'"0.40.16"'* ]] || { echo "Ollama is not 0.40.16: $v"; return 1; }
}

step() {  # step NAME LOG COMMAND...
  local name=$1 log=$2 code
  shift 2
  echo "$(date '+%F %T') $name start" >> "$log"
  if check >> "$log" 2>&1; then
    "$@" >> "$log" 2>&1
    code=$?
  else
    code=99
  fi
  echo "$name EXIT $code" >> "$log"
}

r4() {
  $PY -u $R/r4_second_llm.py probe && $PY -u $R/r4_second_llm.py run ncit-doid-2024 && $PY -u $R/r4_second_llm.py run anatomy
}

while [[ ! -f $R/engine_check/engine_check.0.40.16.json ]]; do sleep 30; done
step R3 $R/r3/r3.log $PY -u $R/r3_kg_all_llm.py router-off starwars-swtor starwars-swg
step R5 $R/r5/r5b.log $PY -u $R/r5_seeds.py llm ncit-doid-2024 1 2
step R4 $R/r4/r4.log r4
echo "$(date '+%F %T') QUEUE DONE"
