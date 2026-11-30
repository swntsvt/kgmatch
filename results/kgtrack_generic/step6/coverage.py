"""Step 6 error analysis, part 4: how much of the alignment the partial reference can judge.

Under the track's rule, a prediction is judged only when its source page is in the reference
or its target is a reference target; every other prediction is ignored. For each run and pair
(test split): query pages, reference pages, predictions, and the share of predictions that is
judged, by the stage that made them.

usage: coverage.py      -> step6/coverage.json
"""
import csv
import json
import pickle
import sys
from collections import Counter
from pathlib import Path

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
from kgmatch.kgtrack import discover_pairs  # noqa: E402

GEN = KGM / "results/kgtrack_generic"
RUNS = {"split": GEN, "held-out": GEN / "other-pairs"}
out = {}
for run, d in RUNS.items():
    tot = Counter()
    for p in discover_pairs():
        st = pickle.load((GEN / "state" / f"{p}.pkl").open("rb"))
        gold, gt, test = st["gold"], st["gold_targets"], st["test"]
        c = Counter()
        for r in csv.DictReader((d / p / "predictions.csv").open()):
            if r["source"] not in test:
                continue
            c["query pages"] += 1
            c["reference pages"] += r["source"] in gold
            if r["predicted"]:
                judged = r["source"] in gold or r["predicted"] in gt
                stage = r["route"]
                c["predictions"] += 1
                c["judged"] += judged
                c[f"predictions by {stage}"] += 1
                c[f"judged by {stage}"] += judged
        out.setdefault(run, {})[p] = dict(c)
        tot.update(c)
        print(f"{run:9s} {p[:30]:30s} query {c['query pages']:6d}  reference {c['reference pages']:5d} "
              f"({c['reference pages'] / c['query pages']:.0%})  predictions {c['predictions']:5d}  "
              f"judged {c['judged'] / c['predictions']:.0%}  (anchors {c['judged by anchor'] / max(c['predictions by anchor'], 1):.0%}, "
              f"LLM {c['judged by llm'] / max(c['predictions by llm'], 1):.0%}, accepted {c['judged by accept'] / max(c['predictions by accept'], 1):.0%})")
    out[run]["all"] = dict(tot)
    print(f"{run:9s} {'all pairs':30s} query {tot['query pages']:6d}  reference {tot['reference pages']:5d} "
          f"({tot['reference pages'] / tot['query pages']:.0%})  predictions {tot['predictions']:5d}  "
          f"judged {tot['judged'] / tot['predictions']:.0%}  unjudged {tot['predictions'] - tot['judged']}")
(Path(__file__).parent / "coverage.json").write_text(json.dumps(out, indent=1))
