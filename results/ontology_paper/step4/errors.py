"""Ontology step 4: assign each test-split error of the frozen Bio-ML runs to a stage.

Rebuilds each frozen run's state before the LLM (Phases 1-2, tuning, routing; embeddings come
from .cache, no LLM calls), checks that it routes every source as the run did, and reads the
run's predictions.csv and llm_decisions.jsonl. Every test source that is an error under our
protocol (test split, scored against the test reference) gets one cause:

  anchor_wrong        an anchor (exact label or variant) names a wrong target
  accept_wrong        Phase 2 auto-accepted a wrong target
  no_candidate        no reference target among the 20 Phase 1 candidates (rejected)
  rejected            a reference target among the candidates, but the source fell below the reject cut
  llm_shortlist       the LLM's 5 candidates hold no reference target (it answered none or picked)
  llm_none            the LLM answered none with a reference target shown
  llm_other           the LLM picked another candidate with a reference target shown
  one_to_one          a right answer dropped by the 1:1 step
  several_targets     the reference gives the source more than one target; kgmatch predicts one,
                      so each further target is a miss (counted whatever the prediction)
  outside_<route>     a source without a reference target was mapped (a false positive only)

"Gain" is the F1 if that cause alone were fixed (an upper bound): a miss becomes a hit, a
wrong target becomes the right one, an outside prediction is dropped, and every further
target is predicted.

usage: errors.py SCRATCH_DIR    -> errors.json, cases.jsonl (one line per error or outside prediction)
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
KGM = HERE.parents[2]
sys.path.insert(0, str(KGM))
from kgmatch.pipeline import parse_args, prepare  # noqa: E402

CONFIG = json.loads((KGM / "configs" / "ontology_paper.json").read_text())
RESULTS = KGM / CONFIG["results"]
TASKS = ("ncit-doid", "neoplas")
WORK = Path(sys.argv[1])  # a scratch folder: prepare() writes ontology_profiles.json there
CAUSES = ("anchor_wrong", "accept_wrong", "no_candidate", "rejected", "llm_shortlist", "llm_none",
          "llm_other", "one_to_one", "several_targets", "outside_anchor", "outside_accept", "outside_llm")


def entity(e, n=6):
    return {"uri": e.uri, "label": e.label, "synonyms": [x for x in e.names if x != e.label][:n],
            "parents": e.parents[:n]}


def f1(tp, pred, ref):
    p, r = tp / max(pred, 1), tp / max(ref, 1)
    return 2 * p * r / (p + r) if p + r else 0.0


def analyse(task):
    run_dir = RESULTS / task
    args = parse_args(CONFIG["common_args"] + CONFIG["runs"][task]["args"] + ["--out", str(WORK / task)])
    st = prepare(args)
    sources, targets, routes, ranked, shortlist = (st["sources"], st["targets"], st["routes"], st["ranked"],
                                                   st["shortlist"])
    rows = {r["source"]: r for r in csv.DictReader(open(run_dir / "predictions.csv"))}
    assert all(rows[s]["route"] == routes[s] for s in sources), "routes differ from the frozen run"
    dec = {x["source"]: x for x in map(json.loads, open(run_dir / "llm_decisions.jsonl"))}
    gold = {s: set(r["gold"].split("|")) for s, r in rows.items() if r["gold"] and r["split"] == "test"}

    counts, delta, cases = Counter(), Counter(), []  # delta: (cause, "tp" | "pred") change if fixed
    tp = pred_n = 0
    for s in sorted(s for s, r in rows.items() if r["split"] == "test"):
        g, p, r = gold.get(s, set()), rows[s]["predicted"] or None, routes[s]
        pred_n += p is not None
        if len(g) > 1:
            counts[("several_targets", "fn")] += len(g) - 1
            delta[("several_targets", "tp")] += len(g) - 1
            delta[("several_targets", "pred")] += len(g) - 1
        if p is not None and p in g:
            tp += 1
            continue
        if not g and p is None:
            continue
        cands = [c.target for c in ranked[s]]
        shown = [c.target for c in shortlist[s]]
        d = dec.get(s)
        if not g:
            cause, fn, fp = f"outside_{r}", 0, 1
        elif p is not None:  # a wrong target
            cause = {"anchor": "anchor_wrong", "accept": "accept_wrong"}.get(r) or (
                "llm_other" if g & set(shown) else "llm_shortlist")
            fn, fp = 1, 1
        else:  # a miss
            fn, fp = 1, 0
            if r == "reject":
                cause = "rejected" if g & set(cands) else "no_candidate"
            elif r == "llm" and not (g & set(shown)):
                cause = "llm_shortlist"
            elif r == "llm" and d["choice"] is None:
                cause = "llm_none"
            elif r == "llm" and d["choice"] not in g:
                cause = "llm_other"  # a wrong pick, then dropped by the 1:1 step
            else:
                cause = "one_to_one"
        counts[(cause, "fn")] += fn
        counts[(cause, "fp")] += fp
        delta[(cause, "tp")] += fn  # fixed: one more hit, or none for an outside prediction
        delta[(cause, "pred")] += -1 if not g else (0 if p is not None else 1)
        rank = next((i + 1 for i, t in enumerate(cands) if t in g), None)
        cases.append({
            "task": task, "cause": cause, "route": r, "source": entity(sources[s]),
            "gold": [entity(targets[t]) for t in sorted(g)],
            "predicted": entity(targets[p]) if p else None,
            "gold_rank": rank, "candidates": len(cands),
            "shortlist": [[c.target, targets[c.target].label, round(c.fused, 4)] for c in shortlist[s]],
            "llm_choice": d["choice"] if d else None, "llm_reason": d["reason"] if d else None,
            "decided_by": rows[s]["decided_by"], "tiebreak": rows[s]["tiebreak"]})
    ref_n = sum(map(len, gold.values()))
    base = f1(tp, pred_n, ref_n)
    metrics = json.loads((run_dir / "metrics.json").read_text())["test"]["matching"]["phase1_2_3"]
    assert (tp, pred_n, ref_n) == (metrics["tp"], metrics["predicted"], metrics["reference"]), "counts differ"

    table = {}
    assert sum(counts[(c, "fn")] for c in CAUSES) == ref_n - tp
    assert sum(counts[(c, "fp")] for c in CAUSES) == pred_n - tp
    for c in CAUSES:
        fixed = f1(tp + delta[(c, "tp")], pred_n + delta[(c, "pred")], ref_n)
        table[c] = {"fn": counts[(c, "fn")], "fp": counts[(c, "fp")], "gain": fixed - base}
    return {"test": {"tp": tp, "predicted": pred_n, "reference": ref_n, "f1": base}, "causes": table}, cases


if __name__ == "__main__":
    out, all_cases = {}, []
    for task in TASKS:
        out[task], cases = analyse(task)
        all_cases += cases
    (HERE / "errors.json").write_text(json.dumps(out, indent=1))
    with open(HERE / "cases.jsonl", "w") as fh:
        for c in all_cases:
            fh.write(json.dumps(c) + "\n")
    for task, t in out.items():
        print(f"== {task}: test tp {t['test']['tp']} / predicted {t['test']['predicted']} / "
              f"reference {t['test']['reference']}, F1 {t['test']['f1']:.4f}")
        for c, v in t["causes"].items():
            print(f"  {c:<15} FN {v['fn']:>4}  FP {v['fp']:>4}  gain {v['gain']:+.4f}")
