#!/usr/bin/env bash
# Rebuild every pair's state (generic loader, held-out fields) and route in all three settings. No LLM.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY=../kgcandgen/venv/bin/python
OUT=results/kgtrack_generic
$PY -m kgmatch.kgtrack --stage prepare --out $OUT
$PY -m kgmatch.kgtrack --stage route --out $OUT
$PY -m kgmatch.kgtrack --stage route --out $OUT --train-on other-pairs
$PY -m kgmatch.kgtrack --stage route --out $OUT --train-on unrelated-pairs
echo "ALL DONE"
