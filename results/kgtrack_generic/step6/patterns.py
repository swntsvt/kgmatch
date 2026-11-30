"""Step 6 error analysis, part 2: title patterns behind each cause (from errors_cases.jsonl).

Each error is labelled by how the titles involved relate. Source = the query page; reference =
the reference target; predicted = kgmatch's target. For an outside page, "reference" is the
page the reference maps to that target instead. The first matching pattern wins:

  1. disambiguation page: the reference or predicted page is a disambiguation page
     (its type, or its abstract says "may refer to")
  2. subpage variant: the two titles share the part before a "/", e.g. "X" and "X/Legends"
  3. qualifier variant: the two titles are the same apart from a trailing "(...)"
  4. spelling variant: the same after case folding and dropping punctuation and spaces
  5. no shared word: the source and reference titles share no word
  6. other

The two titles compared are reference and predicted when kgmatch predicted something, and
source and reference otherwise.

usage: patterns.py         -> step6/patterns.json; prints counts and examples
"""
import json
import pickle
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
from kgmatch.kg_pairs import DISAMBIG  # noqa: E402

HERE = Path(__file__).resolve().parent
SD = KGM / "results/kgtrack_generic/state"
cases = [json.loads(line) for line in (HERE / "errors_cases.jsonl").open()]
QUAL = re.compile(r"\s*\([^)]*\)\s*$")
PATTERNS = ["disambiguation page", "subpage variant", "qualifier variant", "spelling variant", "no shared word", "other"]


def title(uri, labels):
    return labels.get(uri) or unquote(uri.rsplit("/resource/", 1)[-1]).replace("_", " ")


def squash(t):
    return re.sub(r"[\W_]+", "", t.casefold())


def words(t):
    return set(re.findall(r"\w+", QUAL.sub("", t).casefold()))


def pattern(src, ref, pred, desc, labels):
    def disamb(u):
        d = desc.get(u, "")
        return bool(u) and ("type: disambiguation" in d or bool(DISAMBIG.search(d[:400])))
    if disamb(ref) or disamb(pred):
        return "disambiguation page"
    a, b = (title(ref, labels), title(pred, labels)) if pred else (title(src, labels), title(ref, labels))
    if "/" in a + b and a.split("/")[0].strip().casefold() == b.split("/")[0].strip().casefold():
        return "subpage variant"
    if QUAL.sub("", a).casefold() == QUAL.sub("", b).casefold() and a != b:
        return "qualifier variant"
    if squash(a) == squash(b):
        return "spelling variant"
    if not words(title(src, labels)) & words(title(ref, labels)):
        return "no shared word"
    return "other"


by_pair = defaultdict(list)
for c in cases:
    by_pair[c["pair"]].append(c)
counts = defaultdict(Counter)       # (run, cause) -> pattern counts
per_pair = defaultdict(Counter)     # (run, pair, cause) -> pattern counts
examples = defaultdict(list)
for pair, cs in by_pair.items():
    ex = pickle.load((SD / f"{pair}.desc.pkl").open("rb"))
    desc, labels = ex["desc"], ex["labels"]
    gold = pickle.load((SD / f"{pair}.pkl").open("rb"))["gold"]
    inv = defaultdict(list)
    for s, ts in gold.items():
        for t in ts:
            inv[t].append(s)
    for c in cs:
        ref = c["gold"]
        if c["cause"].startswith("outside"):
            ref = sorted(inv[c["predicted"]])[0]   # the reference's own source for that target
            pat = pattern(c["source"], c["predicted"], None, desc, labels)
            a, b = title(c["source"], labels), title(ref, labels)
            pat = ("disambiguation page" if pat == "disambiguation page" else
                   "subpage variant" if "/" in a + b and a.split("/")[0].casefold() == b.split("/")[0].casefold() else
                   "qualifier variant" if QUAL.sub("", a).casefold() == QUAL.sub("", b).casefold() else
                   "spelling variant" if squash(a) == squash(b) else "other")
            shown = (title(c["source"], labels), "→", title(c["predicted"], labels), "| reference source:", b)
        else:
            pat = pattern(c["source"], ref, c["predicted"], desc, labels)
            shown = (title(c["source"], labels), "| reference:", title(ref, labels), "| predicted:",
                     title(c["predicted"], labels) if c["predicted"] else "none")
        c["pattern"] = pat
        counts[(c["run"], c["cause"])][pat] += 1
        per_pair[(c["run"], pair, c["cause"])][pat] += 1
        if len(examples[(c["run"], c["cause"], pat)]) < 4:
            examples[(c["run"], c["cause"], pat)].append(f"{pair.split('-')[-1]}: " + " ".join(shown))

for run in ("split", "held-out"):
    print(f"\n######## {run}")
    for (r, cause), cnt in sorted(counts.items(), key=lambda kv: -sum(kv[1].values())):
        if r != run:
            continue
        print(f"\n== {cause} ({sum(cnt.values())})  " + "  ".join(f"{p}: {cnt[p]}" for p in PATTERNS if cnt[p]))
        if run == "split":
            for p in PATTERNS:
                for e in examples[(run, cause, p)][:3]:
                    print(f"     [{p}] {e}")
out = {f"{r} | {c}": dict(cnt) for (r, c), cnt in counts.items()}
out["per_pair"] = {f"{r} | {p} | {c}": dict(cnt) for (r, p, c), cnt in per_pair.items()}
(HERE / "patterns.json").write_text(json.dumps(out, indent=1))
with (HERE / "errors_cases.jsonl").open("w") as f:
    for c in cases:
        f.write(json.dumps(c) + "\n")
