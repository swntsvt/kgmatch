"""Step 4: ablations replayed from a run's saved LLM answers (no new calls), with bootstrap CIs.

Rebuilds each pair's final alignment exactly as the match stage does (anchors after the
anchor check, auto-accepts, LLM picks, greedy 1:1), then varies one part at a time. Routing
variants that only shrink the set of LLM pages (a lower accept target, a larger reject
budget) are replayed with the saved answers too.

usage: replay.py [RUN_DIR]     (default results/kgtrack, the first full run)
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
from kgmatch.kg_pairs import kg_eval, route_pairs  # noqa: E402
from kgmatch.kgtrack import discover_pairs, one_to_one  # noqa: E402

RUN = Path(sys.argv[1]) if len(sys.argv) > 1 else KGM / "results/kgtrack"
SD = RUN / "state"
pairs = discover_pairs()
states = {p: pickle.load((SD / f"{p}.pkl").open("rb")) for p in pairs}
extras = {p: pickle.load((SD / f"{p}.desc.pkl").open("rb")) for p in pairs}
run_routing = pickle.load((SD / "routing.pkl").open("rb"))
decisions = {p: [json.loads(line) for line in (RUN / p / "llm_decisions.jsonl").open()] for p in pairs}


def final_alignment(p, routing, anchor_check=True, one2one=True):
    st, r = states[p], routing[p]
    anchors, gold, val = st["anchors"], st["gold"], st["val"]
    page = {d["source"]: d for d in decisions[p] if d["kind"] == "page"}
    check = {d["source"]: d for d in decisions[p] if d["kind"] == "anchor-check"}
    proposed = {s: d["candidates"][d["choice"] - 1][0] for s, d in check.items()
                if d["choice"] and d["candidates"][d["choice"] - 1][0] != anchors[s]}
    fixes = sum(1 for s, t in proposed.items() if s in val and s in gold and t in gold[s])
    breaks = sum(1 for s in proposed if s in val and s in gold and anchors[s] in gold[s])
    use = anchor_check and fixes > breaks
    claims = {s: (t, 3.0) for s, t in {**anchors, **(proposed if use else {})}.items()}
    claims.update({s: (t, 2.0 + r["router"][s]) for s, t in r["accepted"].items()})
    prob = {s: dict(c) for s, c in r["ranked"].items()}
    missing = 0
    for s in r["llm"]:
        d = page.get(s)
        if d is None:
            missing += 1
            continue
        if d["choice"]:
            t = d["candidates"][d["choice"] - 1][0]
            claims[s] = (t, prob[s].get(t, 0.0))
    if one2one:
        return one_to_one(claims), missing
    return {s: t for s, (t, _) in claims.items()}, missing


def per_source(st, pred, pop):
    """Each population source's (tp, fp, reference) under the KG-track rule."""
    gold, gt = st["gold"], st["gold_targets"]
    out = []
    for s in sorted(pop):
        t = pred.get(s)
        if s in gold:
            out.append((int(t in gold[s]) if t else 0, int(bool(t) and t not in gold[s]), len(gold[s])))
        elif t and t in gt:
            out.append((0, 1, 0))
        else:
            out.append((0, 0, 0))
    return np.array(out)


def f1(a):
    tp, fp, ref = a.sum(0)
    p, r = tp / max(tp + fp, 1), tp / max(ref, 1)
    return 2 * p * r / max(p + r, 1e-9)


def evaluate(name, preds, n_boot=1000):
    rng = np.random.default_rng(0)
    arrs = {p: per_source(states[p], preds[p][0], states[p]["test"]) for p in pairs}
    point = {p: f1(a) for p, a in arrs.items()}
    boots = {p: np.array([f1(a[rng.integers(0, len(a), len(a))]) for _ in range(n_boot)]) for p, a in arrs.items()}
    mean_boot = np.mean([boots[p] for p in pairs], axis=0)
    row = {p: {"f1": point[p], "ci": list(np.percentile(boots[p], [2.5, 97.5])), "unanswered": preds[p][1]}
           for p in pairs}
    row["mean"] = {"f1": float(np.mean(list(point.values()))), "ci": list(np.percentile(mean_boot, [2.5, 97.5]))}
    print(f"{name:46s} mean {row['mean']['f1']:.3f} [{row['mean']['ci'][0]:.3f}, {row['mean']['ci'][1]:.3f}]  |  "
          + "  ".join(f"{p.split('-')[-1][:6]} {row[p]['f1']:.3f}" for p in pairs)
          + ("" if not any(preds[p][1] for p in pairs) else
             f"  (LLM pages without a saved answer: {sum(preds[p][1] for p in pairs)})"), flush=True)
    return row


results = {}
results["as run"] = evaluate("as run", {p: final_alignment(p, run_routing) for p in pairs})
results["no anchor check"] = evaluate("without the anchor check",
                                      {p: final_alignment(p, run_routing, anchor_check=False) for p in pairs})
results["no 1:1"] = evaluate("without the 1:1 step", {p: final_alignment(p, run_routing, one2one=False) for p in pairs})
quiet = lambda *a: None  # noqa: E731
for acc, bud in ((0.97, 0.02), (0.99, 0.05), (0.97, 0.05)):
    routing = route_pairs(states, acc, bud, log=quiet)
    calls = sum(len(routing[p]["llm"]) for p in pairs)
    results[f"accept {acc:.0%}, budget {bud:.0%}"] = evaluate(
        f"accept {acc:.0%}, budget {bud:.0%} ({calls} page questions)", {p: final_alignment(p, routing) for p in pairs})

# classes and properties: exact label only vs exact label + LLM (all sources, no split)
schema = {}
for p in pairs:
    m = json.loads((RUN / p / "metrics.json").read_text())["schema"]
    schema[p] = {k: {"exact": m[k]["exact_label"]["f1"], "llm": m[k]["llm"]["f1"], "reference": m[k]["reference"]}
                 for k in ("class", "property")}
results["schema"] = schema
for k in ("class", "property"):
    print(f"{k:10s} F1 exact label only / with the LLM: " + "  ".join(
        f"{p.split('-')[-1][:6]} {schema[p][k]['exact']:.3f}/{schema[p][k]['llm']:.3f}" for p in pairs)
          + f"  | mean {np.mean([schema[p][k]['exact'] for p in pairs]):.3f}/{np.mean([schema[p][k]['llm'] for p in pairs]):.3f}")
out = Path(__file__).resolve().parent / f"replay_{RUN.name}.json"
out.write_text(json.dumps(results, indent=1, default=float))
print("REPLAY DONE", out, flush=True)
