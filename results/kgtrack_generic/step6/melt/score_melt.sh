#!/usr/bin/env bash
# Score the frozen runs (and the first run) with MELT 3.3's evaluator, offline: MELT and its
# dependencies are read from the local Maven cache (~/.m2), nothing is downloaded. The alignments
# are scored from XML-escaped copies (escape_alignments.py; kgmatch writes "&" unescaped).
#   results/kgtrack_generic/step6/melt/score_melt.sh   -> melt_scores.csv next to this script
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
KGM="$(cd "$HERE/../../../.." && pwd)"
REFS="${KGMATCH_DATA_ROOT:-$HOME/oaei_track_cache}/oaei.webdatacommons.org/knowledgegraph/v4/references"
R=~/.m2/repository
jar() { ls "$R/$1"/*/*.jar | grep -v -e sources -e javadoc | sort -V | tail -1; }  # newest cached version
CP=$(for a in de/uni-mannheim/informatik/dws/melt/{matching-eval,matching-data,matching-base,yet-another-alignment-api} \
       com/googlecode/cqengine/cqengine com/googlecode/concurrent-trees/concurrent-trees \
       org/slf4j/slf4j-api org/slf4j/slf4j-simple org/apache/commons/{commons-text,commons-csv,commons-lang3}; do jar "$a"; done | paste -sd: -)
BUILD="$HERE/build"; mkdir -p "$BUILD"
PY="${KGMATCH_PYTHON:-$KGM/../kgcandgen/venv/bin/python}"
"$PY" "$HERE/escape_alignments.py" "$BUILD/alignments" split="$KGM/results/kgtrack_generic" \
  held-out="$KGM/results/kgtrack_generic/other-pairs" first-run="$KGM/results/kgtrack"
javac -d "$BUILD" -cp "$CP" "$HERE/ScoreKgTrack.java"
java -cp "$BUILD:$CP" ScoreKgTrack "$REFS" \
  split="$BUILD/alignments/split" held-out="$BUILD/alignments/held-out" \
  first-run="$BUILD/alignments/first-run" > "$HERE/melt_scores.csv"
echo "wrote $HERE/melt_scores.csv"
