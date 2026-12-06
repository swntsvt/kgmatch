"""A2 of plan.md: would a per-task check on validation have switched the LLM off? (no new LLM answers)

For each frozen run, validation counts are the run's `all` counts minus its `test` counts in
metrics.json: tp, predicted and reference (pairs) add up because the validation and test splits
partition the sources (precision_recall_f1 counts pairs restricted to a source set).

Rule, fixed in plan.md before any number here was computed: the no-LLM matcher is whichever of
Phase 1 alone and Phase 1+2 has the higher validation F1; the LLM stays on if the full pipeline's
validation F1 is at least that, otherwise the task reports that no-LLM matcher. No margin.

Reported per task: the three validation F1, the decision, and the test-split F1 and benchmark F1
that the decision gives against the frozen run's.

usage: a2_llm_check.py   -> results/review_runs/a2/scores.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ONTO = ROOT / "results" / "ontology_paper"
OUT = Path(__file__).resolve().parent / "a2"
RUNS = ("anatomy", "ncit-doid-2024", "neoplas-2024", "omim-ordo-2024", "pharm-2024", "body-2024")
MATCHERS = ("phase1_only", "phase1_2", "phase1_2_3")


def run_dir(run: str) -> Path:
    a = json.loads((ONTO / f"run_info.{run}.json").read_text())["args"]
    return ROOT / a[a.index("--out") + 1]


def f1(tp: int, predicted: int, reference: int) -> float:
    return 2 * tp / (predicted + reference) if predicted + reference else 0.0


def main() -> None:
    res = {"rule": "LLM on iff validation F1 of the full pipeline >= max(Phase 1 alone, Phase 1+2); no margin",
           "tasks": {}}
    for run in RUNS:
        m = json.loads((run_dir(run) / "metrics.json").read_text())
        val = {}
        for k in MATCHERS:
            a, t = m["all"]["matching"][k], m["test"]["matching"][k]
            c = {x: a[x] - t[x] for x in ("tp", "predicted", "reference")}
            assert min(c.values()) >= 0, (run, k, c)
            val[k] = {**c, "f1": f1(**c)}
        ref_sources = m["validation"]["reference_sources"]
        assert ref_sources <= val["phase1_2_3"]["reference"] <= 1.2 * ref_sources, (run, ref_sources)
        assert len({v["reference"] for v in val.values()}) == 1, run
        no_llm = max(("phase1_only", "phase1_2"), key=lambda k: val[k]["f1"])
        llm_on = val["phase1_2_3"]["f1"] >= val[no_llm]["f1"]
        chosen = "phase1_2_3" if llm_on else no_llm
        bench = m["benchmark"]
        bioml = bench["protocol"].startswith("Bio-ML")
        row = {
            "validation_f1": {k: val[k]["f1"] for k in MATCHERS},
            "validation_counts": val,
            "validation_reference_sources": ref_sources,
            "no_llm_matcher": no_llm,
            "llm_on": llm_on,
            "chosen": chosen,
            "test_f1": {"frozen": m["test"]["matching"]["phase1_2_3"]["f1"],
                        "checked": m["test"]["matching"][chosen]["f1"]},
            "benchmark_protocol": bench["protocol"],
        }
        if bioml:
            row["benchmark_f1"] = {"frozen": bench["phase1_2_3"]["all_predictions"]["f1"],
                                   "checked": bench[chosen]["all_predictions"]["f1"],
                                   **{k: bench[k]["all_predictions"]["f1"] for k in MATCHERS}}
        res["tasks"][run] = row
        print(f"{run:16s} val F1 p1 {val['phase1_only']['f1']:.3f} p12 {val['phase1_2']['f1']:.3f} "
              f"full {val['phase1_2_3']['f1']:.3f} -> LLM {'on ' if llm_on else 'off'} ({chosen}); "
              f"test F1 {row['test_f1']['frozen']:.3f} -> {row['test_f1']['checked']:.3f}"
              + (f"; benchmark {row['benchmark_f1']['frozen']:.3f} -> {row['benchmark_f1']['checked']:.3f}"
                 if bioml else ""))
    OUT.mkdir(exist_ok=True)
    (OUT / "scores.json").write_text(json.dumps(res, indent=2) + "\n")


if __name__ == "__main__":
    main()
