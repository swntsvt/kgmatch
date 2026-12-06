"""Score R3 of plan.md: the KG track's split run with the router off, against the frozen routing.

Reads r3/<VARIANT>/<PAIR>/predictions.csv and llm_decisions.jsonl (kgtrack.match_pair's outputs)
and the frozen state. Test-split F1 as Table 2 (kg_pairs.kg_eval's rule: a pair is judged when
its source is in the reference, or as a false positive when its target is), with per-source
counts resampled 1,000 times (seed 0) and a paired interval for router-off minus frozen, as
results/kgtrack_generic/step6/replay_runs.py does. Also: LLM questions and time per variant, what
the LLM said about the pages the frozen router auto-accepted or rejected, and how much of
router-off's extra output the reference can judge.

usage: score_r3.py [PAIR ...]     -> results/review_runs/r3/scores.json and a printed table
"""
import csv
import json
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from kgmatch import kgtrack  # noqa: E402
from kgmatch.kg_pairs import judged  # noqa: E402

FROZEN = ROOT / "results" / "kgtrack_generic"
OUT = HERE / "r3"
VARIANTS = ("frozen", "router-off")


def read(variant: str, pair: str):
    d = OUT / variant / pair
    with (d / "predictions.csv").open() as fh:
        rows = {r["source"]: r for r in csv.DictReader(fh)}
    dec = [json.loads(x) for x in (d / "llm_decisions.jsonl").open()]
    return rows, dec, json.loads((d / "metrics.json").read_text())


def per_source(st, pred):
    gold, gt = st["gold"], st["gold_targets"]
    out = []
    for s in sorted(st["test"]):
        t = pred.get(s)
        if s in gold:
            out.append((int(t in gold[s]) if t else 0, int(bool(t) and t not in gold[s]), len(gold[s])))
        else:
            out.append((0, int(bool(t) and t in gt), 0))
    return np.array(out)


def f1(a):
    tp, fp, ref = a.sum(0)
    p, r = tp / np.maximum(tp + fp, 1), tp / np.maximum(ref, 1)
    return 2 * p * r / np.maximum(p + r, 1e-9)


def score_pair(pair: str) -> dict:
    state, _ = kgtrack.load_pair(FROZEN / "state", pair)
    data = {v: read(v, pair) for v in VARIANTS}
    preds = {v: {s: r["predicted"] for s, r in rows.items() if r["predicted"]} for v, (rows, _, _) in data.items()}
    arrs = {v: per_source(state, p) for v, p in preds.items()}
    for v, (_, _, m) in data.items():
        assert abs(float(f1(arrs[v])) - m["instances"]["phase1_2_3"]["test"]["f1"]) < 1e-9, (pair, v)
    idx = np.random.default_rng(0).integers(0, len(arrs["frozen"]), (1000, len(arrs["frozen"])))
    boots = {v: np.array([f1(a[i]) for i in idx]) for v, a in arrs.items()}
    res = {"pair": pair}
    for v, (_, _, m) in data.items():
        info = json.loads((OUT / v / f"run_info.{pair}.json").read_text())
        res[v] = {"test_f1": float(f1(arrs[v])), "ci": [float(x) for x in np.percentile(boots[v], [2.5, 97.5])],
                  "test": m["instances"]["phase1_2_3"]["test"], "all_sources": m["instances"]["phase1_2_3"]["all"],
                  "overall_all_sources_f1": m["overall_all_sources"]["f1"],
                  "page_questions": m["llm"]["page_questions"], "anchor_checks": m["llm"]["anchor_checks"],
                  "schema_questions": m["llm"]["schema_questions"], "new_calls": info["new_calls"],
                  "seconds": info["seconds"]}
    d = boots["router-off"] - boots["frozen"]
    res["router-off minus frozen"] = {"value": res["router-off"]["test_f1"] - res["frozen"]["test_f1"],
                                      "ci": [float(x) for x in np.percentile(d, [2.5, 97.5])]}

    # what the LLM said about the pages the frozen router decided without it
    frozen_rows = data["frozen"][0]
    with (FROZEN / "state" / "routing.pkl").open("rb") as fh:
        routing = pickle.load(fh)[pair]
    pages = {x["source"]: x for x in data["router-off"][1] if x["kind"] == "page"}
    said = {}
    for route in ("accept", "llm", "reject"):
        group = [s for s, r in frozen_rows.items() if r["route"] == route and s in pages]
        top = {s: routing["ranked"][s][0][0] for s in group}
        picks = {s: (pages[s]["candidates"][pages[s]["choice"] - 1][0] if pages[s]["choice"] else None) for s in group}
        j = [judged(state, s, picks[s]) for s in group if picks[s]]
        said[route] = {"asked": len(group), "none": sum(picks[s] is None for s in group),
                       "top1": sum(picks[s] == top[s] for s in group),
                       "other": sum(picks[s] not in (None, top[s]) for s in group),
                       "picks_judged": sum(x is not None for x in j), "picks_right": sum(x is True for x in j)}
    res["llm_said_by_frozen_route"] = said

    # router-off's output on test pages, against the frozen run's
    test = state["test"]
    a, b = preds["frozen"], preds["router-off"]
    new = [s for s in b if s in test and s not in a]
    changed = [s for s in b if s in test and s in a and b[s] != a[s]]
    dropped = [s for s in a if s in test and s not in b]
    jn = [judged(state, s, b[s]) for s in new]
    res["test_output"] = {"frozen_predictions": sum(s in test for s in a), "router_off_predictions": sum(s in test for s in b),
                          "new": len(new), "new_judged": sum(x is not None for x in jn), "new_right": sum(x is True for x in jn),
                          "changed": len(changed), "dropped": len(dropped)}
    return res


def main(argv):
    pairs = argv[1:] or ["starwars-swtor", "starwars-swg"]
    out = {p: score_pair(p) for p in pairs}
    (OUT / "scores.json").write_text(json.dumps(out, indent=1) + "\n")
    for p, r in out.items():
        d = r["router-off minus frozen"]
        print(f"{p}: test F1 frozen {r['frozen']['test_f1']:.3f}, router off {r['router-off']['test_f1']:.3f}, "
              f"difference {d['value']:+.3f} [{d['ci'][0]:+.3f}, {d['ci'][1]:+.3f}]; page questions "
              f"{r['frozen']['page_questions']} -> {r['router-off']['page_questions']}")
        print(f"  LLM said, by frozen route: {r['llm_said_by_frozen_route']}")
        print(f"  test output: {r['test_output']}")


if __name__ == "__main__":
    main(sys.argv)
