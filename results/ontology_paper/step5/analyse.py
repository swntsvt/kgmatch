"""Ontology step 5 (appendix): score the frozen Anatomy run (results/ontology_paper/anatomy) against
the first run (results/anatomy: hand-written text, the vertebra and spelling rules, bge-large),
with bootstrap intervals, and score both the way OAEI does.

Metrics, from each run's predictions.csv:
  test_f1     our protocol: P/R/F1 over the test split's sources (80%)
  accuracy    share of test reference sources whose prediction is a reference target
  oaei_all    OAEI Anatomy: every predicted pair against the whole reference (1,516 pairs),
              validation sources included (kgmatch tuned on them, so this is not like-for-like)
  oaei_ref    the same, keeping predictions whose source is in the reference
Recall+ is the recall on the reference pairs that StringEquiv misses. Our StringEquiv pairs
classes whose normalised labels are equal; the official baseline finds 946 pairs at P 0.997.
Intervals resample source classes (1,000 times, seed 0); differences are paired.

usage: analyse.py    -> analysis.json and printed tables
"""
import importlib.util
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("step3_analyse", HERE.parent / "step3" / "analyse.py")
step3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step3)
KGM, read, score, SEED, N_BOOT = step3.KGM, step3.read, step3.score, step3.SEED, step3.N_BOOT
from kgmatch.ontology import load_ontology, load_reference, normalise  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

RUNS = {"first": KGM / "results" / "anatomy", "frozen": KGM / "results" / "ontology_paper" / "anatomy"}
METRICS = ("test_f1", "accuracy", "oaei_all", "oaei_ref")


def string_equiv(preset):
    sources, targets = load_ontology(preset["source"]), load_ontology(preset["target"])
    by_label = defaultdict(set)
    for u, e in targets.items():
        by_label[normalise(e.label)].add(u)
    return {(s, t) for s, e in sources.items() for t in by_label.get(normalise(e.label), ())}


def counts(rows, sources, ref):
    out = {k: np.zeros((len(sources), 3)) for k in METRICS}
    for i, s in enumerate(sources):
        r = rows[s]
        pred = {(s, r["predicted"])} if r["predicted"] else set()
        if r["split"] == "test":
            g = {(s, x) for x in r["gold"].split("|")} if r["gold"] else set()
            out["test_f1"][i] = (len(pred & g), len(pred), len(g))
            if g:
                out["accuracy"][i] = (len(pred & g), 1, 1)
        g = {(s, t) for t in ref.get(s, ())}
        out["oaei_all"][i] = (len(pred & g), len(pred), len(g))
        out["oaei_ref"][i] = (len(pred & g), len(pred) if g else 0, len(g))
    return out


def main():
    preset = PRESETS["anatomy"]
    ref = load_reference(preset["reference"])
    pairs = {(s, t) for s, ts in ref.items() for t in ts}
    se = string_equiv(preset)
    rows = {name: read(d) for name, d in RUNS.items()}
    assert rows["first"].keys() == rows["frozen"].keys()
    sources = sorted(rows["frozen"])
    arrays = {name: counts(r, sources, ref) for name, r in rows.items()}
    idx = np.random.default_rng(SEED).integers(0, len(sources), (N_BOOT, len(sources)))
    result = {"string_equiv": {"pairs": len(se), "precision": len(se & pairs) / len(se),
                               "recall": len(se & pairs) / len(pairs)}}
    for metric in METRICS:
        vals, boots = {}, {}
        for name in RUNS:
            c = arrays[name][metric]
            tot = c.sum(0)
            vals[name] = {"value": float(score(c, metric)), "tp": int(tot[0]), "predicted": int(tot[1]),
                          "reference": int(tot[2])}
            if metric != "accuracy":
                vals[name].update(precision=tot[0] / max(tot[1], 1), recall=tot[0] / max(tot[2], 1))
            boots[name] = score(c, metric, idx)
            vals[name]["ci"] = [float(x) for x in np.percentile(boots[name], [2.5, 97.5])]
        d = boots["frozen"] - boots["first"]
        result[metric] = {**vals, "frozen_minus_first": {"value": vals["frozen"]["value"] - vals["first"]["value"],
                                                         "ci": [float(x) for x in np.percentile(d, [2.5, 97.5])]}}
    hard = pairs - se
    for name, r in rows.items():
        pred = {(s, x["predicted"]) for s, x in r.items() if x["predicted"]}
        result.setdefault("recall_plus", {})[name] = len(pred & hard) / len(hard)
    (HERE / "analysis.json").write_text(json.dumps(result, indent=1))
    s = result["string_equiv"]
    print(f"StringEquiv (ours): {s['pairs']} pairs, P {s['precision']:.3f}, R {s['recall']:.3f}")
    for metric in METRICS:
        m = result[metric]
        f = lambda v: f"{v['value']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f})" + (  # noqa: E731
            f" P {v['precision']:.3f} R {v['recall']:.3f}" if "precision" in v else "")
        d = m["frozen_minus_first"]
        print(f"  {metric:<9} first {f(m['first'])}  frozen {f(m['frozen'])}  "
              f"diff {d['value']:+.3f} ({d['ci'][0]:+.3f} to {d['ci'][1]:+.3f})")
    print("  recall+ " + "  ".join(f"{k} {v:.3f}" for k, v in result["recall_plus"].items()))


if __name__ == "__main__":
    main()
