"""A1 of plan.md: Bio-ML 2024 local ranking (no LLM).

For each row of refs_equiv/test.cands.tsv (a test source, its reference target and Bio-ML's 100
candidate targets), the candidates are ranked by
  phase1  the lexical score: kgmatch's Phase 1 TF-IDF (phase1_candidates.generate_candidates,
          asked for every target so that the score of each listed candidate is exactly Phase 1's;
          a target sharing no character n-gram scores 0)
  phase2  the dense cosine of the frozen run's encoder (phase2_embeddings.score_candidates)
  fused   the frozen run's tuned weight * lexical + (1 - weight) * dense (phase2_embeddings.fuse)
Ties break on the target URI, as the pipeline does. Reported per task: Hits@1, Hits@5 and MRR of
the reference target, as Bio-ML's local ranking scores them. Candidates the pipeline does not
load (classes marked use_in_alignment=false) are counted; a reference target that is not loaded
ranks last.

usage: a1_local_ranking.py [TASK ...] [--limit N]   -> results/review_runs/a1/<TASK>.json
"""
import argparse
import ast
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from kgmatch import pipeline  # noqa: E402
from kgmatch.phase1_candidates import generate_candidates  # noqa: E402
from kgmatch.phase2_embeddings import Encoder, fuse, score_candidates  # noqa: E402

TASKS = {"ncit-doid-2024": "ncit-doid", "neoplas-2024": "snomed-ncit.neoplas", "omim-ordo-2024": "omim-ordo",
         "pharm-2024": "snomed-ncit.pharm", "body-2024": "snomed-fma.body"}
CANDS = Path.home() / "oaei_track_cache" / "zenodo" / "bio-ml-2024" / "extracted"
OUT = ROOT / "results" / "review_runs" / "a1"
PAIRS_PER_CHUNK = 8_000_000  # source-target scores held at once (memory)


def read_cands(path: Path):
    rows = []
    with path.open() as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            rows.append((r["SrcEntity"], r["TgtEntity"], list(ast.literal_eval(r["TgtCandidates"]))))
    return rows


def lexical(sources, targets, wanted: dict[str, set[str]]) -> dict[tuple[str, str], float]:
    out, srcs = {}, sorted(wanted)
    size = max(16, PAIRS_PER_CHUNK // max(len(targets), 1))
    for lo in range(0, len(srcs), size):
        chunk = {s: sources[s] for s in srcs[lo:lo + size]}
        cands = generate_candidates(chunk, targets, top_k=len(targets))
        for s, c in cands.items():
            w = wanted[s]
            out.update({(s, t): v for t, v in c if t in w})
    return out


def rank_scores(ranks: list[int]) -> dict:
    n = len(ranks)
    return {"hits_at_1": sum(r == 1 for r in ranks) / n, "hits_at_5": sum(r <= 5 for r in ranks) / n,
            "mrr": sum(1 / r for r in ranks) / n, "n": n}


def task(name: str, limit: int) -> dict:
    info = json.loads((ROOT / "results" / "ontology_paper" / f"run_info.{name}.json").read_text())
    a = info["args"]
    i = a.index("--out")
    args = pipeline.parse_args(a[:i] + a[i + 2:])
    frozen_out = ROOT / a[i + 1]
    weight = json.loads((frozen_out / "metrics.json").read_text())["thresholds"]["weight"]
    tick = time.perf_counter()
    unused = {"source": set(), "target": set()}
    sources = pipeline.load_ontology(args.source, skipped=unused["source"])
    targets = pipeline.load_ontology(args.target, skipped=unused["target"])
    rows = read_cands(CANDS / TASKS[name] / "refs_equiv" / "test.cands.tsv")
    if limit:
        rows = rows[:limit]
    gold_in_cands = sum(g in c for _, g, c in rows)
    missing_src = sum(s not in sources for s, _, _ in rows)
    missing_tgt = sum(t not in targets for _, g, c in rows for t in set(c) | {g})
    rows = [(s, g, c if g in c else c + [g]) for s, g, c in rows if s in sources]
    wanted = {}
    for s, g, c in rows:
        wanted.setdefault(s, set()).update(t for t in c if t in targets)
    lex = lexical(sources, targets, wanted)
    t_lex = time.perf_counter() - tick
    encoder = Encoder(args.embedding_model, cache_dir=Path(args.cache_dir) / "embeddings")
    cand_lists = {s: [(t, lex.get((s, t), 0.0)) for t in sorted(ts)] for s, ts in wanted.items()}
    scored = score_candidates(cand_lists, sources, targets, encoder)
    fused = fuse(scored, weight)
    t_all = time.perf_counter() - tick
    by = {"phase1": {s: sorted(cs, key=lambda c: (-c.lexical, c.target)) for s, cs in scored.items()},
          "phase2": {s: sorted(cs, key=lambda c: (-c.dense, c.target)) for s, cs in scored.items()},
          "fused": fused}
    res = {"task": name, "weight": weight, "rows": len(rows), "reference_target_listed": gold_in_cands,
           "sources_not_loaded": missing_src, "candidates_not_loaded": missing_tgt,
           "seconds": {"lexical": round(t_lex, 1), "total": round(t_all, 1)}, "limit": limit}
    for k, ranked in by.items():
        ranks = []
        for s, g, c in rows:
            order = [x.target for x in ranked[s] if x.target in set(c)]
            ranks.append(order.index(g) + 1 if g in order else len(c))
        res[k] = rank_scores(ranks)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="*", default=list(TASKS))
    ap.add_argument("--limit", type=int, default=0)
    opt = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name in opt.tasks:
        res = task(name, opt.limit)
        if not opt.limit:
            (OUT / f"{name}.json").write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
