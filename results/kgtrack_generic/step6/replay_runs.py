"""Step 6: the two frozen runs replayed from their saved LLM answers (no new calls), with
bootstrap CIs, and the anchor-check variants of each run.

Rebuilds each pair's final alignment as the match stage does (anchors after the anchor check,
auto-accepts, LLM picks, greedy 1:1), checks that it reproduces the run's own F1, then varies
the anchor-check decision only.

usage: replay_runs.py      -> step6/replay_runs.json and a printed table
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
from kgmatch.kgtrack import discover_pairs, one_to_one  # noqa: E402

GEN = KGM / "results/kgtrack_generic"
SD = GEN / "state"
pairs = discover_pairs()
states = {p: pickle.load((SD / f"{p}.pkl").open("rb")) for p in pairs}
RUNS = {"split": (GEN, SD / "routing.pkl"), "held-out": (GEN / "other-pairs", SD / "routing.other-pairs.pkl")}


def load(run):
    d, rp = RUNS[run]
    routing = pickle.load(rp.open("rb"))
    dec = {p: [json.loads(line) for line in (d / p / "llm_decisions.jsonl").open()] for p in pairs}
    met = {p: json.loads((d / p / "metrics.json").read_text()) for p in pairs}
    return routing, dec, met


def proposals(p, dec):
    anchors = states[p]["anchors"]
    check = {d["source"]: d for d in dec if d["kind"] == "anchor-check"}
    return {s: d["candidates"][d["choice"] - 1][0] for s, d in check.items()
            if d["choice"] and d["candidates"][d["choice"] - 1][0] != anchors[s]}


def final_alignment(p, r, dec, use_check):
    anchors = states[p]["anchors"]
    page = {d["source"]: d for d in dec if d["kind"] == "page"}
    claims = {s: (t, 3.0) for s, t in {**anchors, **(proposals(p, dec) if use_check else {})}.items()}
    claims.update({s: (t, 2.0 + r["router"][s]) for s, t in r["accepted"].items()})
    prob = {s: dict(c) for s, c in r["ranked"].items()}
    for s in r["llm"]:
        d = page.get(s)
        if d and d["choice"]:
            t = d["candidates"][d["choice"] - 1][0]
            claims[s] = (t, prob[s].get(t, 0.0))
    return one_to_one(claims)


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
    p, r = tp / max(tp + fp, 1), tp / max(ref, 1)
    return 2 * p * r / max(p + r, 1e-9)


def evaluate(preds, n_boot=1000):
    rng = np.random.default_rng(0)
    arrs = {p: per_source(states[p], preds[p]) for p in pairs}
    point = {p: float(f1(a)) for p, a in arrs.items()}
    boots = {p: np.array([f1(a[rng.integers(0, len(a), len(a))]) for _ in range(n_boot)]) for p, a in arrs.items()}
    mean_boot = np.mean([boots[p] for p in pairs], axis=0)
    row = {p: {"f1": point[p], "ci": [float(x) for x in np.percentile(boots[p], [2.5, 97.5])]} for p in pairs}
    row["mean"] = {"f1": float(np.mean(list(point.values()))),
                   "ci": [float(x) for x in np.percentile(mean_boot, [2.5, 97.5])]}
    return row, boots


def show(name, row):
    print(f"{name:44s} mean {row['mean']['f1']:.3f} [{row['mean']['ci'][0]:.3f}, {row['mean']['ci'][1]:.3f}]  |  "
          + "  ".join(f"{p.split('-')[-1][:6]} {row[p]['f1']:.3f}" for p in pairs), flush=True)


results, boots = {}, {}
for run in RUNS:
    routing, dec, met = load(run)
    used = {p: met[p]["llm"]["anchor_check_used"] for p in pairs}
    rate = {p: len(proposals(p, dec[p])) / max(len(states[p]["anchors"]), 1) for p in pairs}
    results[f"{run}: re-point share of anchors"] = rate
    print(f"{run}: anchor check used {used}; share of anchors the LLM would re-point "
          + "  ".join(f"{p.split('-')[-1][:6]} {rate[p]:.2f}" for p in pairs))
    for name, use in (("as run", used), ("anchor check off", {p: False for p in pairs}),
                      ("anchor check on", {p: True for p in pairs})):
        row, b = evaluate({p: final_alignment(p, routing[p], dec[p], use[p]) for p in pairs})
        key = f"{run}: {name}"
        results[key], boots[key] = row, b
        show(key, row)
        if name == "as run":
            off = {p: abs(row[p]["f1"] - met[p]["instances"]["phase1_2_3"]["test"]["f1"]) for p in pairs}
            assert max(off.values()) < 1e-9, f"replay does not reproduce {run}: {off}"


def paired(a, b):
    """Difference of means (b - a) with a paired bootstrap interval (same resamples)."""
    d = np.mean([boots[b][p] for p in pairs], axis=0) - np.mean([boots[a][p] for p in pairs], axis=0)
    return float(results[b]["mean"]["f1"] - results[a]["mean"]["f1"]), [float(x) for x in np.percentile(d, [2.5, 97.5])]


for a, b in (("split: as run", "held-out: as run"), ("held-out: as run", "held-out: anchor check off"),
             ("split: as run", "split: anchor check off")):
    diff, ci = paired(a, b)
    results[f"{b} minus {a}"] = {"diff": diff, "ci": ci}
    print(f"{b} minus {a}: {diff:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}]")
(Path(__file__).resolve().parent / "replay_runs.json").write_text(json.dumps(results, indent=1))
print("REPLAY DONE")
