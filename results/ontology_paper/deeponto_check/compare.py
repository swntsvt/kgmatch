"""Check kgmatch's Bio-ML benchmark scorer against DeepOnto, Bio-ML's official evaluator.

For each Bio-ML run's final predictions (predictions.csv) this computes:
  deeponto   deeponto.align.oaei.matching_eval, the official global-matching evaluation of the
             semi-supervised setting: refs_equiv/test.tsv as the reference, train.tsv as the
             ignored ("null") mappings, and predictions involving a class annotated
             use_in_alignment=false removed (get_ignored_class_index on both ontologies, loaded
             with DeepOnto's own OWLAPI loader). DeepOnto rounds P, R and F1 to 3 decimals, so the
             counts are also taken from the same DeepOnto mapping objects.
  kgmatch    kgmatch.pipeline.benchmark_scores ("all_predictions"), as in each run's metrics.json
  kgmatch, ignored classes removed   the same, after dropping the predictions DeepOnto drops
The reference and training TSVs are Zenodo's 2024 files; their pairs equal the 2022 files'
(checked here against each run's preset).

usage: JAVA_HOME=... venv/bin/python compare.py [EXTRA_RUN ...]   -> comparison.json, printed table
  EXTRA_RUN  name=task=path, e.g. dry2024=neoplas-2024=/path/to/run (a run folder with predictions.csv)
"""
import csv
import json
from collections import defaultdict
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KGM = HERE.parents[2]
sys.path.insert(0, str(KGM))
from deeponto import init_jvm  # noqa: E402

init_jvm("8g")  # before deeponto.onto, which otherwise asks for the JVM memory interactively
from deeponto.align.evaluation import AlignmentEvaluator  # noqa: E402
from deeponto.align.mapping import EntityMapping, ReferenceMapping  # noqa: E402
from deeponto.align.oaei import get_ignored_class_index, matching_eval, remove_ignored_mappings  # noqa: E402
from deeponto.onto import Ontology  # noqa: E402

from kgmatch.ontology import load_reference  # noqa: E402
from kgmatch.pipeline import PRESETS, benchmark_scores  # noqa: E402

ZENODO = Path.home() / "oaei_track_cache" / "zenodo" / "bio-ml-2024" / "extracted"
TSV = {"ncit-doid": ZENODO / "ncit-doid" / "refs_equiv", "neoplas": ZENODO / "snomed-ncit.neoplas" / "refs_equiv",
       # the three tasks added on 2026-12-03 (../bioml_more_plan.md)
       "omim-ordo": ZENODO / "omim-ordo" / "refs_equiv", "pharm": ZENODO / "snomed-ncit.pharm" / "refs_equiv",
       "body": ZENODO / "snomed-fma.body" / "refs_equiv"}
R = KGM / "results"
RUNS = [  # (name, preset, run folder)
    ("first", "ncit-doid", R / "ncit-doid"), ("first", "neoplas", R / "neoplas"),
    ("frozen", "ncit-doid", R / "ontology_paper" / "ncit-doid"), ("frozen", "neoplas", R / "ontology_paper" / "neoplas"),
    ("no_demos", "ncit-doid", R / "ontology_paper" / "ablation_no_demos" / "ncit-doid"),
    ("no_demos", "neoplas", R / "ontology_paper" / "ablation_no_demos" / "neoplas"),
    ("frozen_2024", "ncit-doid-2024", R / "ontology_paper" / "bioml2024" / "ncit-doid"),
    ("frozen_2024", "neoplas-2024", R / "ontology_paper" / "bioml2024" / "neoplas"),
    ("frozen_2024", "omim-ordo-2024", R / "ontology_paper" / "bioml2024" / "omim-ordo"),
    ("frozen_2024", "pharm-2024", R / "ontology_paper" / "bioml2024" / "pharm"),
    ("frozen_2024", "body-2024", R / "ontology_paper" / "bioml2024" / "body"),
]
_ignored = {}


def pairs(path):
    return {(s, t) for s, ts in load_reference(path).items() for t in ts}


def ignored_index(preset):
    """use_in_alignment=false classes of both ontologies, via DeepOnto (cached per preset)."""
    if preset not in _ignored:
        idx = defaultdict(lambda: False)
        for side in ("source", "target"):
            try:
                idx.update(get_ignored_class_index(Ontology(str(PRESETS[preset][side]))))
            except KeyError:  # the 2022 files do not declare use_in_alignment: no class is ignored
                pass
        _ignored[preset] = idx
    return _ignored[preset]


def check(name, preset, run_dir):
    task = preset.removesuffix("-2024")
    test_tsv, train_tsv = TSV[task] / "test.tsv", TSV[task] / "train.tsv"
    ref, null = pairs(PRESETS[preset]["reference"]), pairs(PRESETS[preset]["validation_reference"])
    tsv_pairs = lambda p: {m.to_tuple() for m in ReferenceMapping.read_table_mappings(str(p), relation="=")}  # noqa: E731
    assert tsv_pairs(test_tsv) == ref and tsv_pairs(train_tsv) == null  # to_tuple() is (head, tail)
    rows = [r for r in csv.DictReader(open(run_dir / "predictions.csv")) if r["predicted"]]
    with tempfile.TemporaryDirectory() as tmp:
        pred_tsv = Path(tmp) / "pred.tsv"
        with open(pred_tsv, "w", newline="") as fh:
            w = csv.writer(fh, delimiter="\t")
            w.writerow(["SrcEntity", "TgtEntity", "Score"])
            for r in rows:
                w.writerow([r["source"], r["predicted"], r["confidence"] or "1.0"])
        idx = ignored_index(preset)
        official = matching_eval(str(pred_tsv), str(test_tsv), str(train_tsv), ignored_class_index=idx)
        # the same computation, unrounded, from DeepOnto's own mapping objects
        preds = remove_ignored_mappings(EntityMapping.read_table_mappings(str(pred_tsv), relation="="), idx)
        n_read = len(EntityMapping.read_table_mappings(str(pred_tsv), relation="="))
    refs_t = {m.to_tuple() for m in ReferenceMapping.read_table_mappings(str(test_tsv), relation="=")}
    null_t = {m.to_tuple() for m in ReferenceMapping.read_table_mappings(str(train_tsv), relation="=")}
    kept = {p.to_tuple() for p in preds} - null_t
    gold = refs_t - null_t
    tp = len(kept & gold)
    d_p, d_r = tp / len(kept), tp / len(gold)
    pred = {r["source"]: (r["predicted"], 1.0, "") for r in rows}
    ours = benchmark_scores(pred, ref, null)["all_predictions"]
    stored = json.loads((run_dir / "metrics.json").read_text())["benchmark"]["phase1_2_3"]["all_predictions"]
    assert abs(ours["f1"] - stored["f1"]) < 1e-12, "benchmark_scores does not reproduce metrics.json"
    pred_kept = {s: v for s, v in pred.items() if not (idx[s] or idx[v[0]])}
    ours_ign = benchmark_scores(pred_kept, ref, null)["all_predictions"]
    return {
        "run": name, "preset": preset, "predictions": len(rows), "read_by_deeponto": n_read,
        "dropped_as_ignored": len(rows) - len(preds), "ignored_classes": sum(idx.values()),
        "deeponto": {**official, "tp": tp, "predicted": len(kept), "reference": len(gold),
                     "precision": d_p, "recall": d_r, "f1": 2 * d_p * d_r / (d_p + d_r)},
        "kgmatch": ours, "kgmatch_ignored_removed": ours_ign,
        "same_as_deeponto": ours["f1"] == 2 * d_p * d_r / (d_p + d_r)
                            and (ours["tp"], ours["predicted"], ours["reference"]) == (tp, len(kept), len(gold)),
        "same_after_removing_ignored": (ours_ign["tp"], ours_ign["predicted"], ours_ign["reference"])
                                       == (tp, len(kept), len(gold)),
    }


def main():
    runs = list(RUNS)
    for extra in sys.argv[1:]:
        name, preset, path = extra.split("=", 2)
        runs.append((name, preset, Path(path)))
    out = [check(*r) for r in runs if (r[2] / "predictions.csv").exists()]
    if not sys.argv[1:]:
        (HERE / "comparison.json").write_text(json.dumps(out, indent=1))
    print(f"{'run':<12} {'preset':<15} {'preds':>6} {'ignored':>7}  {'DeepOnto P/R/F1':<20} {'kgmatch P/R/F1':<20} same")
    for o in out:
        d, k = o["deeponto"], o["kgmatch"]
        print(f"{o['run']:<12} {o['preset']:<15} {o['predictions']:>6} {o['dropped_as_ignored']:>7}  "
              f"{d['P']:.3f}/{d['R']:.3f}/{d['F1']:.3f}      {k['precision']:.3f}/{k['recall']:.3f}/{k['f1']:.3f}      "
              f"{o['same_as_deeponto']} (after removing ignored: {o['same_after_removing_ignored']})")


if __name__ == "__main__":
    main()
