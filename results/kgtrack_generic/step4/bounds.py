"""Step 4: no-LLM bounds for threshold, label-budget, component and held-out variants.

For each variant and pair: auto-accepts, LLM calls (pages + anchor checks), the no-LLM F1
floor and the perfect-LLM F1 ceiling on the test split. Everything is computed from the
saved states in results/kgtrack_generic/state; nothing is written there.

usage: bounds.py            -> step4/bounds.json and a printed summary
"""
import json
import pickle
import random
import sys
from pathlib import Path

import numpy as np

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
import kgmatch.kg_pairs as kp  # noqa: E402
from kgmatch.kg_pairs import FEATURES, route_fold, route_pairs  # noqa: E402
from kgmatch.kgtrack import bounds, discover_pairs  # noqa: E402

SD = KGM / "results/kgtrack_generic/state"
OUT = Path(__file__).resolve().parent
pairs = discover_pairs()
states = {p: pickle.load((SD / f"{p}.pkl").open("rb")) for p in pairs}
quiet = lambda *a: None  # noqa: E731
results = {}


def summarise(name, routing, sts=None):
    sts = sts or states
    row = {}
    for p in pairs:
        b = bounds(sts[p], routing[p])
        row[p] = {"accepted": b["accepted"], "calls": b["llm_calls"] + b["anchor_checks"],
                  "floor": b["floor_f1"], "ceiling": b["ceiling_f1"]}
    row["mean"] = {k: float(np.mean([row[p][k] for p in pairs])) for k in ("floor", "ceiling")}
    row["mean"]["calls"] = int(sum(row[p]["calls"] for p in pairs))
    results[name] = row
    print(f"{name:52s} floor {row['mean']['floor']:.3f}  ceiling {row['mean']['ceiling']:.3f}  "
          f"calls {row['mean']['calls']:6d}  |  " + "  ".join(
              f"{p.split('-')[-1][:6]} {row[p]['floor']:.3f}/{row[p]['ceiling']:.3f}" for p in pairs), flush=True)


# 1. thresholds (split setting) -------------------------------------------------------
for acc in (0.97, 0.99, 0.995):
    for bud in (0.01, 0.02, 0.05):
        summarise(f"split accept {acc:.1%} budget {bud:.0%}", route_pairs(states, acc, bud, log=quiet))

# 2. label budget: a seeded quarter or half of each pair's validation split (5% / 10% of
#    its reference); the test split is unchanged. The fusion weight stays the one chosen on
#    the full validation split (prepare), a small advantage for the smaller budgets.
for share in (0.25, 0.5):
    lab = {}
    for p, st in states.items():
        g = sorted(s for s in st["val"] if s in st["gold"])
        o = sorted(s for s in st["val"] if s not in st["gold"])
        random.Random(7).shuffle(g)
        random.Random(7).shuffle(o)
        lab[p] = set(g[: round(share * len(g))]) | set(o[: round(share * len(o))])
    summarise(f"split with {share * 20:.0f}% of the reference as labels", route_fold(states, lab, log=quiet))


# 3. components ------------------------------------------------------------------------
def without_links(st):
    """Candidates from the lexical top 20 only: drop link-only candidates and their features."""
    X = st["X"]
    keep = X[:, FEATURES.index("lex_rank")] < 25
    X = X[keep].copy()
    X[:, FEATURES.index("struct_rank")] = 25
    X[:, FEATURES.index("struct_score")] = 0.0
    return {**st, "X": X, "keys": [k for k, m in zip(st["keys"], keep) if m]}


nolink = {p: without_links(st) for p, st in states.items()}
summarise("split without link-based candidates", route_pairs(nolink, log=quiet), nolink)

real_probs = kp.pooled_pair_probs
kp.pooled_pair_probs = lambda sts, labelled=None: {p: st["X"][:, FEATURES.index("fused")].astype(float)
                                                    for p, st in sts.items()}
summarise("split without the pair scorer (fused score)", route_pairs(states, log=quiet))
kp.pooled_pair_probs = real_probs


# 4. held-out settings: thresholds from the training pairs, or label-free per pair ---------
def label_free(st, r, target=0.99, budget=0.02, min_n=20):
    """Accept the largest top-scoring group whose mean router score reaches ``target``; reject
    open pages below the mass cut that loses at most ``budget`` of the expected matches (the
    top-5 mass, capped at 1, summed over open pages, plus every anchor)."""
    R, mass = r["router"], r["mass"]
    order = sorted(R, key=lambda s: -R[s])
    run, k = 0.0, 0
    for i, s in enumerate(order, 1):
        run += R[s]
        if i >= min_n and run / i >= target:
            k = i
    accepted = {s: r["ranked"][s][0][0] for s in order[:k]}
    e = {s: min(1.0, m) for s, m in mass.items()}
    allowed = budget * (sum(e.values()) + len(st["anchors"]))
    lost, cut = 0.0, -np.inf
    for s in sorted(mass, key=lambda s: mass[s]):
        if lost + e[s] > allowed:
            break
        lost += e[s]
        cut = mass[s] + 1e-12
    llm = sorted(s for s in R if s not in accepted and mass[s] >= cut)
    return {**r, "accepted": accepted, "llm": llm, "reject_threshold": cut}


split = pickle.load((SD / "routing.pkl").open("rb"))
summarise("split (as run): own labelled thresholds", split)
summarise("split, label-free thresholds", {p: label_free(states[p], split[p]) for p in pairs})
for setting in ("other-pairs", "unrelated-pairs"):
    ho = pickle.load((SD / f"routing.{setting}.pkl").open("rb"))
    summarise(f"{setting}: thresholds from training pairs", ho)
    summarise(f"{setting}: label-free thresholds", {p: label_free(states[p], ho[p]) for p in pairs})
    for p in pairs:
        lf = label_free(states[p], ho[p])
        results[f"{setting}: label-free thresholds"][p].update(
            reject_cut=lf["reject_threshold"], own_split_cut=split[p]["reject_threshold"],
            pooled_cut=ho[p]["reject_threshold"])

(OUT / "bounds.json").write_text(json.dumps(results, indent=1, default=float))
print("BOUNDS DONE", flush=True)
