"""Step 6 error analysis, part 4b: a seeded sample of split-run predictions the reference cannot
judge (source outside the reference and target not a reference target), for reading by hand.

usage: sample_unjudged.py N     -> prints the cases; writes step6/sample_unjudged.jsonl
"""
import csv
import json
import pickle
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sample_cases import info  # noqa: E402  (prints title, type and abstract)

SD = HERE.parent / "state"
GEN = HERE.parent
sys.path.insert(0, str(HERE.parents[2]))
from kgmatch.kgtrack import discover_pairs  # noqa: E402

pool = []
for p in discover_pairs():
    st = pickle.load((SD / f"{p}.pkl").open("rb"))
    for r in csv.DictReader((GEN / p / "predictions.csv").open()):
        if r["source"] in st["test"] and r["predicted"] and r["source"] not in st["gold"] \
                and r["predicted"] not in st["gold_targets"]:
            pool.append({"pair": p, "source": r["source"], "predicted": r["predicted"], "route": r["route"]})
sample = sorted(random.Random(0).sample(pool, int(sys.argv[1])), key=lambda c: (c["pair"], c["source"]))
print(f"{len(pool)} unjudged predictions; routes in the pool:",
      {k: sum(c['route'] == k for c in pool) for k in ("anchor", "accept", "llm")})
with (HERE / "sample_unjudged.jsonl").open("w") as f:
    loaded = {}
    for i, c in enumerate(sample):
        if c["pair"] not in loaded:
            loaded = {c["pair"]: pickle.load((SD / f"{c['pair']}.desc.pkl").open("rb"))}
        ex = loaded[c["pair"]]
        print(f"#{i} {c['pair'].split('-')[-1]} [{c['route']}]")
        print(f"   S: {info(c['source'], ex['desc'], ex['labels'])}")
        print(f"   K: {info(c['predicted'], ex['desc'], ex['labels'])}")
        f.write(json.dumps({"id": i, **c}) + "\n")
