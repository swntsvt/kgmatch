"""Ablation on Anatomy: the frozen settings without solved examples (--demos none).

A labelled ablation, run after the frozen Anatomy run (configs/ontology_paper.json, run
"anatomy-no-demos"). Three runs:
  first      results/anatomy: hand-written Anatomy text, the vertebra and spelling rules, bge-large
  no_demos   this ablation: the frozen settings with --demos none
  frozen     results/ontology_paper/anatomy: the paper's appendix run
The frozen and ablation runs differ only in the solved examples, so frozen minus no_demos is the
examples' effect. No_demos minus first is everything else at once: the prompt text and "ignore"
line, the string rules (Phase 1) and the encoder (Phase 2).

Metrics are step 5's (../step5/analyse.py): test_f1, accuracy, oaei_all, oaei_ref, recall+, with
the same bootstrap (source classes, 1,000 times, seed 0, paired differences). On the LLM's close
calls it adds, as analyse.py does for Bio-ML:
  none rates      test close calls with and without a reference target; also over the test
                  close calls with a reference target that all three runs asked
  transitions     each test close call's answer, no_demos -> frozen
  accuracy        step 2's close-call accuracy on validation and test: over close calls with a
                  reference target, a pick is right when it is a reference target and "none" is
                  right when no reference target is in the shortlist. Anatomy's predictions.csv
                  holds the reference targets of both splits. As in step 2, the validation
                  questions leave out the frozen run's 3 solved examples (its metrics.json
                  "demos"); this reproduces step 2's Anatomy check exactly (113 questions).

usage: analyse_anatomy.py    -> analysis_anatomy.json and printed tables
"""
import csv
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("step5_analyse", HERE.parent / "step5" / "analyse.py")
step5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step5)
KGM, read, score, SEED, N_BOOT = step5.KGM, step5.read, step5.score, step5.SEED, step5.N_BOOT
from kgmatch.ontology import load_reference  # noqa: E402
from kgmatch.pipeline import PRESETS  # noqa: E402

RUNS = {"first": KGM / "results" / "anatomy", "no_demos": HERE / "anatomy",
        "frozen": KGM / "results" / "ontology_paper" / "anatomy"}
COMPARISONS = [("frozen", "no_demos"), ("no_demos", "first"), ("frozen", "first")]


def diff_ci(a, b):
    return [float(x) for x in np.percentile(a - b, [2.5, 97.5])]


def metrics(rows, ref):
    sources = sorted(rows["frozen"])
    arrays = {name: step5.counts(r, sources, ref) for name, r in rows.items()}
    idx = np.random.default_rng(SEED).integers(0, len(sources), (N_BOOT, len(sources)))
    out = {}
    for metric in step5.METRICS:
        vals, boots = {}, {}
        for name in RUNS:
            c = arrays[name][metric]
            tot = c.sum(0)
            vals[name] = {"value": float(score(c, metric))}
            if metric != "accuracy":
                vals[name].update(precision=tot[0] / max(tot[1], 1), recall=tot[0] / max(tot[2], 1))
            boots[name] = score(c, metric, idx)
            vals[name]["ci"] = [float(x) for x in np.percentile(boots[name], [2.5, 97.5])]
        out[metric] = vals
        for a, b in COMPARISONS:
            out[metric][f"{a}_minus_{b}"] = {"value": vals[a]["value"] - vals[b]["value"],
                                             "ci": diff_ci(boots[a], boots[b])}
    return out


def gold_of(run_dir):
    return {r["source"]: set(r["gold"].split("|")) for r in csv.DictReader(open(run_dir / "predictions.csv"))
            if r["gold"]}


def outcome(x, gold):
    if x["choice"] is None:
        return "none"
    if x["source"] in gold:
        return "correct" if x["choice"] in gold[x["source"]] else "wrong"
    return "picked"


def right(x, gold):
    if x["choice"] is not None:
        return x["choice"] in gold
    return not any(t in gold for t, *_ in x["shortlist"])


def close_calls(rows):
    gold = gold_of(RUNS["frozen"])
    assert all(gold_of(d) == gold for d in RUNS.values())
    split = {s: r["split"] for s, r in rows["frozen"].items()}
    demos = set(json.loads((RUNS["frozen"] / "metrics.json").read_text())["demos"])
    dec = {name: {x["source"]: x for x in map(json.loads, open(d / "llm_decisions.jsonl"))}
           for name, d in RUNS.items()}
    out = {"none_rate": {}, "close_calls": {}}
    for name, d in dec.items():
        test = [x for s, x in d.items() if split[s] == "test"]
        out["close_calls"][name] = {"all": len(d), "test": len(test)}
        for group, keep in (("with reference target", True), ("without reference target", False)):
            xs = [x for x in test if (x["source"] in gold) == keep]
            out["none_rate"].setdefault(group, {})[name] = {
                "n": len(xs), "none": sum(x["choice"] is None for x in xs),
                "rate": sum(x["choice"] is None for x in xs) / len(xs)}
    common = set.intersection(*(set(d) for d in dec.values()))
    qs = [s for s in common if split[s] == "test" and s in gold]
    out["none_rate_common_test"] = {"n": len(qs), **{name: sum(d[s]["choice"] is None for s in qs) / len(qs)
                                                     for name, d in dec.items()}}
    trans = {}
    for s in sorted(dec["no_demos"].keys() & dec["frozen"].keys()):
        if split[s] == "test":
            group = "with reference target" if s in gold else "without reference target"
            key = f"{outcome(dec['no_demos'][s], gold)} -> {outcome(dec['frozen'][s], gold)}"
            trans.setdefault(group, Counter())[key] += 1
    out["test_transitions_no_demos_to_frozen"] = {g: dict(sorted(c.items())) for g, c in trans.items()}
    # step 2's close-call accuracy: (1) the examples alone, over every close call the two runs share;
    # (2) all three runs, over the close calls asked in all of them
    for label, names in (("examples", ("no_demos", "frozen")), ("all_runs", tuple(RUNS))):
        common = set.intersection(*(set(dec[n]) for n in names))
        entry = {}
        for sp in ("val", "test"):
            qs = sorted(s for s in common if split[s] == sp and s in gold and s not in demos)
            hit = {n: np.array([right(dec[n][s], gold[s]) for s in qs], float) for n in names}
            idx = np.random.default_rng(SEED).integers(0, len(qs), (N_BOOT, len(qs)))
            e = {"questions": len(qs), **{n: float(h.mean()) for n, h in hit.items()}}
            for a, b in COMPARISONS:
                if a in names and b in names:
                    d = hit[a] - hit[b]
                    e[f"{a}_minus_{b}"] = {"value": float(d.mean()),
                                           "ci": [float(x) for x in np.percentile(d[idx].mean(1), [2.5, 97.5])]}
            entry[sp] = e
        out[f"close_call_accuracy_{label}"] = entry
    return out


def main():
    preset = PRESETS["anatomy"]
    ref = load_reference(preset["reference"])
    rows = {name: read(d) for name, d in RUNS.items()}
    assert rows["first"].keys() == rows["frozen"].keys() == rows["no_demos"].keys()
    same_route = sum(rows["no_demos"][s]["route"] == r["route"] for s, r in rows["frozen"].items())
    result = {"same_route_as_frozen": same_route, "sources": len(rows["frozen"]), **metrics(rows, ref)}
    pairs = {(s, t) for s, ts in ref.items() for t in ts}
    hard = pairs - step5.string_equiv(preset)
    result["recall_plus"] = {name: len({(s, x["predicted"]) for s, x in r.items() if x["predicted"]} & hard)
                             / len(hard) for name, r in rows.items()}
    result.update(close_calls(rows))
    (HERE / "analysis_anatomy.json").write_text(json.dumps(result, indent=1))

    print(f"routes equal to the frozen run: {same_route} of {len(rows['frozen'])}")
    for metric in step5.METRICS:
        m = result[metric]
        f = lambda v: f"{v['value']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f})" + (  # noqa: E731
            f" P {v['precision']:.3f} R {v['recall']:.3f}" if "precision" in v else "")
        print(f"== {metric}: " + "  ".join(f"{n} {f(m[n])}" for n in RUNS))
        print("   " + "  ".join(f"{a}-{b} {m[f'{a}_minus_{b}']['value']:+.3f} "
                                f"({m[f'{a}_minus_{b}']['ci'][0]:+.3f} to {m[f'{a}_minus_{b}']['ci'][1]:+.3f})"
                                for a, b in COMPARISONS))
    print("recall+ " + "  ".join(f"{k} {v:.3f}" for k, v in result["recall_plus"].items()))
    print("close calls " + json.dumps(result["close_calls"]))
    for g, r in result["none_rate"].items():
        print(f"none rate, test, {g}: " + "  ".join(f"{n} {v['none']}/{v['n']} ({v['rate']:.1%})" for n, v in r.items()))
    c = result["none_rate_common_test"]
    print(f"none rate, test, with reference target, asked in all runs ({c['n']}): "
          + "  ".join(f"{n} {c[n]:.1%}" for n in RUNS))
    for g, c in result["test_transitions_no_demos_to_frozen"].items():
        print(f"no_demos -> frozen, {g}: " + "; ".join(f"{k} {v}" for k, v in c.items()))
    for label in ("examples", "all_runs"):
        for sp, e in result[f"close_call_accuracy_{label}"].items():
            diffs = "  ".join(f"{k} {v['value']:+.3f} ({v['ci'][0]:+.3f} to {v['ci'][1]:+.3f})"
                              for k, v in e.items() if isinstance(v, dict))
            print(f"close-call accuracy [{label}], {sp} ({e['questions']}): "
                  + "  ".join(f"{n} {e[n]:.3f}" for n in RUNS if n in e) + f"  {diffs}")


if __name__ == "__main__":
    main()
