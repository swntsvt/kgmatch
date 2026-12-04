"""The paper's cost table: time, LLM questions and memory of every frozen run.

Per run:
  sources, targets     entities on each side (ontology runs: classes the loader keeps; KG: wiki pages,
                       summed over the five pairs)
  questions            LLM questions asked (ontology: close calls plus 1:1 tiebreaks judged by the
                       LLM; KG: page questions, anchor checks and schema questions)
  new_answers          questions answered by the model rather than the prompt cache. KG runs record it.
                       Ontology runs do not, so it is estimated from the shared, append-only cache
                       (.cache/llm_gemma4_26b.jsonl): the runs ran one after another, so the lines a
                       run added lie between the last line the previous run used and the last line it
                       used itself; a run's lines are found by the reasons in its answers.
  llm_seconds          time spent on LLM questions (ontology: Phase 3 and tiebreaks; KG: the LLM step)
  seconds_per_answer   llm_seconds / new_answers (four requests in parallel)
  minutes_as_run       wall time of the frozen run (run_info), with embeddings cached during tuning
  cold                 measure_cold.py: everything before the LLM on an empty cache, and its peak memory
  every_source_hours   estimate: asking the LLM once per source entity at the same rate

usage: cost.py [COLD_SCRATCH]   -> results/cost/cost.json (needs cold.json and the local LLM cache;
       with COLD_SCRATCH, the folder measure_cold.py wrote to, first records in cold.json whether
       each ontology rerun routed every class as its frozen run did)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ONTO = ROOT / "results" / "ontology_paper"
KG = ROOT / "results" / "kgtrack_generic"
CACHE = ROOT / ".cache" / "llm_gemma4_26b.jsonl"
HERE = Path(__file__).resolve().parent
REPORTED = ("anatomy", "ncit-doid-2024", "neoplas-2024", "omim-ordo-2024", "pharm-2024", "body-2024")
KG_PAIRS = ("marvelcinematicuniverse-marvel", "memoryalpha-memorybeta", "memoryalpha-stexpanded",
            "starwars-swg", "starwars-swtor")


def onto_runs() -> list[tuple[str, str, Path]]:
    runs = []
    for p in ONTO.glob("run_info.*.json"):
        info = json.loads(p.read_text())
        a = info["args"]
        runs.append((info["started"], info["run"], ROOT / a[a.index("--out") + 1]))
    return sorted(runs)


def reasons(out: Path) -> list[str]:
    found = []
    for name in ("llm_decisions.jsonl", "tiebreaks.jsonl"):
        p = out / name
        if p.exists():
            found += [r["reason"] for r in map(json.loads, p.read_text().splitlines()) if r.get("reason")]
    return found


def new_answers() -> dict[str, int | None]:
    """Lines each ontology run added to the shared cache (None for the first run, whose start is unknown)."""
    first = {}
    for i, line in enumerate(CACHE.read_text().splitlines()):
        if line.strip():
            first.setdefault(json.loads(json.loads(line)["answer"]).get("reason"), i)
    out, prev_end = {}, None
    for _, run, path in onto_runs():
        rs = reasons(path)
        end = max(first[r] for r in rs)
        out[run] = None if prev_end is None else min(len(rs), end - prev_end)
        prev_end = end
    return out


def check_routes(scratch: Path, cold: dict) -> None:
    """Record in cold.json whether each ontology rerun routed every source class as its frozen run did."""
    import csv
    outs = {run: path for _, run, path in onto_runs()}
    for run, entry in cold.items():
        if entry["kind"] != "ontology":
            continue
        route = lambda p: {r["source"]: r["route"] for r in csv.DictReader((p / "predictions.csv").open())}  # noqa: E731
        frozen, rerun = route(outs[run]), route(scratch / run / "out")
        entry["same_routes_as_frozen"] = frozen == rerun
        print(f"{run}: {sum(frozen[s] != rerun.get(s) for s in frozen)} of {len(frozen)} routes differ")
    (HERE / "cold.json").write_text(json.dumps(cold, indent=1) + "\n")


def main(argv: list[str]) -> None:
    cold = json.loads((HERE / "cold.json").read_text())
    if argv:
        check_routes(Path(argv[0]), cold)
    assert all(e["same_routes_as_frozen"] for e in cold.values() if e["kind"] == "ontology")
    fresh = new_answers()
    table = {}
    for started, run, path in onto_runs():
        if run not in REPORTED:
            continue
        info = json.loads((ONTO / f"run_info.{run}.json").read_text())
        m = json.loads((path / "metrics.json").read_text())
        t = m["timings_seconds"]
        questions = m["all"]["routing"]["llm"] + m["all"]["tiebreak"]["judged_by_llm"]
        assert questions == len(reasons(path)), run
        llm = t["phase3"] + t["tiebreak"]
        c = cold[run]
        assert c["sources"] == sum(m["all"]["routing"].values()), f"{run}: the cold run should load the same sources"
        table[run] = {"kind": "ontology", "sources": c["sources"], "targets": c["targets"],
                      "close_calls": m["all"]["routing"]["llm"], "questions": questions,
                      "new_answers": fresh[run], "llm_seconds": round(llm, 1),
                      "seconds_per_answer": round(llm / fresh[run], 3),
                      "minutes_as_run": info["minutes"],
                      "warm_prepare_seconds": round(t["load"] + t["phase1"] + t["phase2"], 1),
                      "cold": {k: c[k] for k in ("wall_seconds", "max_rss_bytes", "timings_seconds")}}
    for run, root in (("split", KG), ("held-out", KG / "other-pairs")):
        info = json.loads((KG / f"run_info.{run}.json").read_text())
        ms = [json.loads((root / p / "metrics.json").read_text()) for p in KG_PAIRS]
        llm = sum(m["llm"]["seconds"] for m in ms)
        new = sum(m["llm"]["new_calls"] for m in ms)
        c = cold["kg"]
        table[f"kg-{run}"] = {"kind": "kg", "sources": c["sources"], "targets": c["targets"],
                              "questions": sum(m["llm"]["calls"] for m in ms), "new_answers": new,
                              "page_questions": sum(m["llm"]["page_questions"] for m in ms),
                              "llm_seconds": round(llm, 1), "seconds_per_answer": round(llm / new, 3),
                              "minutes_as_run": info["minutes"],
                              "cold": {k: c[k] for k in ("wall_seconds", "max_rss_bytes", "per_pair")}}
    for row in table.values():
        row["every_source_hours"] = round(row["sources"] * row["seconds_per_answer"] / 3600, 1)
    (HERE / "cost.json").write_text(json.dumps(table, indent=1) + "\n")
    for run, r in table.items():
        print(f"{run:16} {r['sources']:>7} -> {r['targets']:>7}  questions {r['questions']:>6} new {r['new_answers']:>6}"
              f"  {r['seconds_per_answer']:.2f} s/answer  as run {r['minutes_as_run']:6.1f} min"
              f"  cold prep {r['cold']['wall_seconds'] / 60:5.1f} min  peak {r['cold']['max_rss_bytes'] / 2**30:4.1f} GiB"
              f"  every source {r['every_source_hours']:5.1f} h")


if __name__ == "__main__":
    main(sys.argv[1:])
