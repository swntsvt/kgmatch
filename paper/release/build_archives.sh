#!/usr/bin/env bash
# Build the release data archives (see archive_README.md) from a checkout at the release tag that
# holds the stored run outputs. Writes release/kgmatch-<tag>-{runs,replay}.tar.gz and their .sha256.
#
# usage: paper/release/build_archives.sh <tag>        (run under caffeinate; the replay archive is ~3 GB)
set -euo pipefail
TAG=${1:?usage: build_archives.sh <tag>}
cd "$(git rev-parse --show-toplevel)"
[ "$(git rev-parse HEAD)" = "$(git rev-parse "$TAG^{commit}")" ] || { echo "HEAD is not $TAG" >&2; exit 1; }
[ -z "$(git status --porcelain)" ] || { echo "the working tree is not clean" >&2; exit 1; }

mkdir -p release
cp paper/release/archive_README.md release/README.md

runs_list() {
  ls .cache/llm_*.jsonl
  git ls-files --others --ignored --exclude-standard results/ontology_paper results/kgtrack_generic \
    | grep -E '/(predictions\.csv|llm_decisions\.jsonl|alignment\.rdf)$'
}
replay_list() {
  ls results/kgtrack_generic/state/*.pkl .cache/embeddings/*.npy
}

build() {
  local name=$1 list=release/files.$1.txt manifest=release/MANIFEST.$1.sha256
  local archive=release/kgmatch-$TAG-$1.tar.gz
  "${name}_list" | LC_ALL=C sort > "$list"
  tr '\n' '\0' < "$list" | xargs -0 shasum -a 256 > "$manifest"
  { cat "$list"; echo release/README.md; echo "$manifest"; } \
    | COPYFILE_DISABLE=1 tar --no-mac-metadata -czf "$archive" -T -
  (cd release && shasum -a 256 "$(basename "$archive")" > "$(basename "$archive").sha256")
  echo "$archive: $(wc -l < "$list" | tr -d ' ') files, $(du -h "$archive" | cut -f1)"
}

build runs
build replay
