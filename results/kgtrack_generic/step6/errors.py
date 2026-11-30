"""Step 6 error analysis, part 1: which stage each test-split error comes from.

For both frozen runs, every reference source page on the test split is a hit or a miss. Each
miss is assigned to the stage that lost it, and each false positive to the stage that made
it (a false positive is a wrong target for a reference page, or a target in the reference
given to a page outside it: the track's partial-reference rule). The data are the saved
predictions.csv, routing, pair states and LLM answers; no new calls.

For each cause, "F1 if fixed" is the pair's F1 with only that cause's errors repaired: a
wrong or missing target becomes the reference target, and an outside page's prediction is
dropped. It is an upper bound on what fixing that cause alone could gain.

usage: errors.py          -> step6/errors.json and step6/errors_cases.jsonl
"""
import csv
import json
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
from kgmatch.kgtrack import discover_pairs  # noqa: E402

GEN = KGM / "results/kgtrack_generic"
SD = GEN / "state"
RUNS = {"split": (GEN, SD / "routing.pkl"), "held-out": (GEN / "other-pairs", SD / "routing.other-pairs.pkl")}
pairs = discover_pairs()

CAUSES = [
    "anchor: exact-label target is wrong",
    "anchor: re-pointed by the anchor check to a wrong page",
    "auto-accept: wrong target",
    "lost in the 1:1 step",
    "no candidate: reference page never generated",
    "rejected: reference page was a candidate but scored below the cut",
    "LLM shortlist: reference page not among the 5 shown",
    "LLM: answered none",
    "LLM: picked another candidate",
    "outside page mapped to a reference target",
]


def f1(tp, fp, n_ref):
    p, r = tp / max(tp + fp, 1), tp / max(n_ref, 1)
    return 2 * p * r / max(p + r, 1e-9)


def analyse(run, pair, routing):
    d, _ = RUNS[run]
    st = pickle.load((SD / f"{pair}.pkl").open("rb"))
    gold, gold_t, test = st["gold"], st["gold_targets"], st["test"]
    cand = defaultdict(set)
    for s, t in st["keys"]:
        cand[s].add(t)
    r = routing[pair]
    page = {x["source"]: x for x in map(json.loads, (d / pair / "llm_decisions.jsonl").open()) if x["kind"] == "page"}
    rows = {x["source"]: x for x in csv.DictReader((d / pair / "predictions.csv").open())}
    tp = fp = 0
    n_ref = sum(len(gold[s]) for s in test if s in gold)
    by = Counter()          # cause -> (fn, fp) handled below
    fn_c, fp_c, cases = Counter(), Counter(), []
    for s in sorted(test):
        row = rows[s]
        pred, route, decided = row["predicted"] or None, row["route"], row["decided_by"]
        if s in gold:
            if pred in gold[s]:
                tp += 1
                continue
            g = sorted(gold[s])[0]
            shown = [t for t, _ in r["ranked"].get(s, [])]
            if route == "anchor":
                cause = ("lost in the 1:1 step" if pred is None else
                         "anchor: re-pointed by the anchor check to a wrong page" if decided == "anchor-checked"
                         else "anchor: exact-label target is wrong")
            elif route == "accept":
                cause = "lost in the 1:1 step" if pred is None else "auto-accept: wrong target"
            elif route == "reject":
                cause = ("rejected: reference page was a candidate but scored below the cut" if g in cand[s]
                         else "no candidate: reference page never generated")
            else:  # llm
                x = page.get(s)
                choice = x["candidates"][x["choice"] - 1][0] if x and x["choice"] else None
                if g not in shown:
                    cause = "LLM shortlist: reference page not among the 5 shown"
                elif choice in gold[s]:
                    cause = "lost in the 1:1 step"
                elif choice is None:
                    cause = "LLM: answered none"
                else:
                    cause = "LLM: picked another candidate"
            fn_c[cause] += 1
            if pred is not None:
                fp_c[cause] += 1
                fp += 1
            cases.append({"run": run, "pair": pair, "source": s, "gold": g, "predicted": pred, "route": route,
                          "cause": cause, "shown": shown})
        elif pred is not None and pred in gold_t:
            fp += 1
            fp_c["outside page mapped to a reference target"] += 1
            cases.append({"run": run, "pair": pair, "source": s, "gold": None, "predicted": pred, "route": route,
                          "cause": "outside page mapped to a reference target", "shown": []})
    base = f1(tp, fp, n_ref)
    out = {"tp": tp, "fp": fp, "fn": n_ref - tp, "reference": n_ref, "f1": base, "causes": {}}
    for c in CAUSES:
        n_fn, n_fp = fn_c[c], fp_c[c]
        fixed = f1(tp + n_fn, fp - n_fp, n_ref)  # repaired targets become hits; outside predictions dropped
        out["causes"][c] = {"fn": n_fn, "fp": n_fp, "f1_if_fixed": fixed, "gain": fixed - base}
    return out, cases


results, all_cases = {}, []
for run, (_, rp) in RUNS.items():
    routing = pickle.load(rp.open("rb"))
    for p in pairs:
        res, cases = analyse(run, p, routing)
        results.setdefault(run, {})[p] = res
        all_cases += cases
        print(f"{run:9s} {p[:30]:30s} F1 {res['f1']:.3f} (tp {res['tp']}, fp {res['fp']}, fn {res['fn']})", flush=True)
    del routing
for run in RUNS:
    print(f"\n== {run}: errors by cause (sum over pairs) and mean F1 gain if fixed")
    for c in CAUSES:
        fn = sum(results[run][p]["causes"][c]["fn"] for p in pairs)
        fp = sum(results[run][p]["causes"][c]["fp"] for p in pairs)
        gain = sum(results[run][p]["causes"][c]["gain"] for p in pairs) / len(pairs)
        per = "  ".join(f"{p.split('-')[-1][:6]} {results[run][p]['causes'][c]['fn']}/{results[run][p]['causes'][c]['fp']}"
                        for p in pairs)
        print(f"  {c:68s} fn {fn:5d} fp {fp:4d}  gain {gain:+.3f} | {per}")
(Path(__file__).parent / "errors.json").write_text(json.dumps(results, indent=1))
with (Path(__file__).parent / "errors_cases.jsonl").open("w") as f:
    for c in all_cases:
        f.write(json.dumps(c) + "\n")
print("ERRORS DONE")
