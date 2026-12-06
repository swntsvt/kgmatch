"""How the first full KG run (results/kgtrack, hand-written "curated" prompt text, accept 99%)
differs from the frozen split run (results/kgtrack_generic, "names" text, accept 97%), beyond the
prompt text. No LLM calls: reads the saved states, routings, decisions and metrics.

Checks, per pair:
  states     the prepared states agree on every field except the run config (wiki texts, page
             counts) and timing; the frozen states add two fields used only by held-out runs
  routing    the first run's states re-routed at 97%/2% (as replay.py's "accept 97%, budget 2%"
             variant does) send exactly the frozen run's pages to the LLM, and those pages are a
             subset of the first run's
  shortlists how many of those shared pages showed the LLM a different candidate list (targets
             an auto-accepted page takes are skipped, so the accept target changes shortlists)
  demos      which of the three solved examples differ (stored in each run's metrics.json)

usage: first_run_diff.py      (writes first_run_diff.json next to this file)
"""
import json
import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KGM = HERE.parents[2]
sys.path.insert(0, str(KGM))
from kgmatch.kg_pairs import route_pairs  # noqa: E402
from kgmatch.kgtrack import discover_pairs, shortlists  # noqa: E402

FIRST, FROZEN = KGM / "results/kgtrack", KGM / "results/kgtrack_generic"
pairs = discover_pairs()


def same(a, b):
    eq = a == b
    return bool(eq.all()) if hasattr(eq, "all") else bool(eq)


states, out = {}, {"pairs": {}}
for p in pairs:
    a = pickle.load((FIRST / "state" / f"{p}.pkl").open("rb"))
    b = pickle.load((FROZEN / "state" / f"{p}.pkl").open("rb"))
    differ = sorted(k for k in set(a) & set(b) if not same(a[k], b[k]))
    assert differ == ["cfg", "seconds"], (p, differ)
    assert sorted(set(b) - set(a)) == ["rec_sources", "weight_hits"] and not set(a) - set(b), p
    states[p] = a
    out["pairs"][p] = {"cfg_fields_differ": sorted(k for k in set(a["cfg"]) | set(b["cfg"])
                                                   if a["cfg"].get(k) != b["cfg"].get(k))}

r_first = pickle.load((FIRST / "state" / "routing.pkl").open("rb"))
r_frozen = pickle.load((FROZEN / "state" / "routing.pkl").open("rb"))
r_replay = route_pairs(states, 0.97, 0.02, log=lambda *a: None)
for p in pairs:
    first, frozen = set(r_first[p]["llm"]), set(r_frozen[p]["llm"])
    assert set(r_replay[p]["llm"]) == frozen, p
    assert frozen <= first, p
    for run, r in ((FIRST, r_first[p]), (FROZEN, r_frozen[p])):  # the routing is what the run asked
        asked = {json.loads(line)["source"] for line in (run / p / "llm_decisions.jsonl").open()
                 if json.loads(line)["kind"] == "page"}
        assert asked == set(r["llm"]), (run.name, p)
    sl_first, sl_frozen = shortlists(states[p], r_first[p]), shortlists(states[p], r_frozen[p])
    changed = sum(1 for s in frozen if [t for t, _ in sl_first[s]] != [t for t, _ in sl_frozen[s]])
    d_first = json.loads((FIRST / p / "metrics.json").read_text())["demos"]
    d_frozen = json.loads((FROZEN / p / "metrics.json").read_text())["demos"]
    out["pairs"][p].update({
        "pages_first": len(first), "pages_frozen": len(frozen), "shortlist_changed": changed,
        "demos_first": d_first, "demos_frozen": d_frozen,
        "demos_differ": len(set(d_frozen) - set(d_first)), "demos_same_order": d_first == d_frozen})

P = out["pairs"].values()
out["total"] = {
    "pages_first": sum(x["pages_first"] for x in P), "pages_frozen": sum(x["pages_frozen"] for x in P),
    "shortlist_changed": sum(x["shortlist_changed"] for x in P),
    "pairs_with_a_different_demo": sum(1 for x in P if x["demos_differ"]),
    "max_demos_differ": max(x["demos_differ"] for x in P)}
(HERE / "first_run_diff.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out["total"], indent=1))
for p, x in out["pairs"].items():
    print(p, x["pages_first"], x["pages_frozen"], x["shortlist_changed"], x["demos_differ"], x["cfg_fields_differ"])
