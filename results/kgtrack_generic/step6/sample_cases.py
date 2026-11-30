"""Step 6 error analysis, part 3: a seeded random sample of split-run errors for reading by hand.

Draws N cases from each group, uniformly over all pairs (seed 0), and prints each page's
title, type and the start of its abstract. Writes step6/sample_<group>.jsonl.

usage: sample_cases.py GROUP N      GROUP: anchor | llm | outside
"""
import json
import pickle
import random
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
SD = HERE.parents[0] / "state"
GROUPS = {"anchor": ("anchor: exact-label target is wrong",),
          "llm": ("LLM: answered none", "LLM: picked another candidate", "LLM shortlist: reference page not among the 5 shown"),
          "outside": ("outside page mapped to a reference target",)}
def info(uri, desc, labels):
    if not uri:
        return "none"
    d = desc.get(uri, "")
    typ = re.search(r"type: (.*)", d)
    ab = re.search(r"abstract: (.*)", d, re.S)
    ab = re.sub(r"\s+", " ", re.sub(r"\{\{.*?\}\}|\{\{[^}]*$", "", ab.group(1))).strip()[:170] if ab else ""
    t = labels.get(uri) or unquote(uri.rsplit("/", 1)[-1])
    return f"{t} [{typ.group(1).strip() if typ else '-'}] {ab}"



def main():
    group, n = sys.argv[1], int(sys.argv[2])
    cases = [c for c in map(json.loads, (HERE / "errors_cases.jsonl").open())
             if c["run"] == "split" and c["cause"] in GROUPS[group]]
    sample = sorted(random.Random(0).sample(cases, min(n, len(cases))), key=lambda c: (c["pair"], c["source"]))
    by_pair = defaultdict(list)
    for i, c in enumerate(sample):
        by_pair[c["pair"]].append((i, c))

    with (HERE / f"sample_{group}.jsonl").open("w") as f:
        for pair, items in by_pair.items():
            ex = pickle.load((SD / f"{pair}.desc.pkl").open("rb"))
            desc, labels = ex["desc"], ex["labels"]
            gold = pickle.load((SD / f"{pair}.pkl").open("rb"))["gold"]
            inv = {t: s for s, ts in gold.items() for t in ts}
            for i, c in items:
                ref = c["gold"] if c["gold"] else inv.get(c["predicted"])
                print(f"#{i} {pair.split('-')[-1]} [{c['cause'].split(':')[0]}, {c.get('pattern')}]")
                print(f"   S: {info(c['source'], desc, labels)}")
                if group == "outside":
                    print(f"   kgmatch → {info(c['predicted'], desc, labels)}")
                    print(f"   reference maps this source to it instead: {info(ref, desc, labels)}")
                else:
                    print(f"   R: {info(ref, desc, labels)}")
                    print(f"   K: {info(c['predicted'], desc, labels)}")
                f.write(json.dumps({"id": i, **c}) + "\n")


if __name__ == "__main__":
    main()
