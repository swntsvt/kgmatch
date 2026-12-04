"""Time the paper runs' preparation on an empty embedding cache, without the LLM.

The frozen runs reused embeddings cached while the settings were tuned, so their recorded Phase 2
times leave out encoding. This reruns, after the frozen runs and for the cost table only, every step
before the LLM with the frozen arguments:
  ontology runs  python -m kgmatch <frozen args> --no-llm      (loading, Phase 1, Phase 2)
  KG track       python -m kgmatch.kgtrack --stage prepare     (the five pairs in one process, as the
                                                               frozen runs share one cache)
each run in its own process with its own empty cache directory, and records wall time, the pipeline's
own timings and peak memory (/usr/bin/time -l). The encoder weights must already be in the Hugging
Face cache: downloads are switched off.

usage: measure_cold.py SCRATCH_DIR [RUN ...]   -> results/cost/cold.json (merged with earlier entries)
Run it in tmux with caffeinate; outputs, caches and logs go to SCRATCH_DIR.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "cost" / "cold.json"
ONTO_RUNS = ("anatomy", "ncit-doid-2024", "neoplas-2024", "omim-ordo-2024", "pharm-2024", "body-2024")
KG_PAIRS = ("marvelcinematicuniverse-marvel", "memoryalpha-memorybeta", "memoryalpha-stexpanded",
            "starwars-swg", "starwars-swtor")
KG_SPLIT = ROOT / "results" / "kgtrack_generic" / "run_info.split.json"


def frozen_args(run: str) -> list[str]:
    args = json.loads((ROOT / "results" / "ontology_paper" / f"run_info.{run}.json").read_text())["args"]
    i = args.index("--out")
    return args[:i] + args[i + 2:]


def kg_args() -> list[str]:
    args = json.loads(KG_SPLIT.read_text())["args"]
    keep = {"--embedding-model", "--seed"}
    out = []
    for i, a in enumerate(args):
        if a in keep:
            out += [a, args[i + 1]]
    return out


def timed(cmd: list[str], log: Path) -> dict:
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUNBUFFERED="1")
    tick = time.perf_counter()
    with log.open("w") as fh:
        code = subprocess.run(["/usr/bin/time", "-l", *cmd], cwd=ROOT, env=env, stdout=fh,
                              stderr=subprocess.STDOUT).returncode
    wall = time.perf_counter() - tick
    text = log.read_text()
    rss = re.search(r"(\d+)\s+maximum resident set size", text)
    if code != 0:
        raise SystemExit(f"failed ({code}): {' '.join(cmd)}; see {log}")
    return {"wall_seconds": round(wall, 1), "max_rss_bytes": int(rss.group(1)) if rss else None, "log": text}


def onto_run(run: str, scratch: Path) -> dict:
    d = scratch / run
    d.mkdir(parents=True, exist_ok=False)
    r = timed([sys.executable, "-u", "-m", "kgmatch", *frozen_args(run), "--no-llm",
               "--out", str(d / "out"), "--cache-dir", str(d / "cache")], d / "run.log")
    m = json.loads((d / "out" / "metrics.json").read_text())
    loaded = re.search(r"Loaded (\d+) source and (\d+) target classes", r["log"])
    return {"kind": "ontology", "args": frozen_args(run) + ["--no-llm"], "wall_seconds": r["wall_seconds"],
            "max_rss_bytes": r["max_rss_bytes"], "timings_seconds": m["timings_seconds"],
            "sources": int(loaded.group(1)), "targets": int(loaded.group(2))}


def kg_track(scratch: Path) -> dict:
    d = scratch / "kg"
    d.mkdir(parents=True, exist_ok=False)
    args = ["--stage", "prepare", "--pairs", *KG_PAIRS, *kg_args()]
    r = timed([sys.executable, "-u", "-m", "kgmatch.kgtrack", *args,
               "--out", str(d / "out"), "--cache-dir", str(d / "cache")], d / "run.log")
    pages = {m[0]: (int(m[1]), int(m[2])) for m in re.findall(
        r"\[prepare\] (\S+): \S+ \((\d+) pages\) -> \S+ \((\d+) pages\)", r["log"])}
    done = dict(re.findall(r"\[prepare\] (\S+): done in ([\d.]+) min", r["log"]))
    assert set(pages) == set(done) == set(KG_PAIRS), "every pair should be prepared"
    return {"kind": "kg", "args": args, "wall_seconds": r["wall_seconds"], "max_rss_bytes": r["max_rss_bytes"],
            "sources": sum(s for s, _ in pages.values()), "targets": sum(t for _, t in pages.values()),
            "per_pair": {p: {"sources": pages[p][0], "targets": pages[p][1], "minutes": float(done[p])}
                         for p in KG_PAIRS}}


def main(argv: list[str]) -> None:
    scratch = Path(argv[0]).resolve()
    wanted = argv[1:] or [*ONTO_RUNS, "kg"]
    result = json.loads(OUT.read_text()) if OUT.exists() else {}
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    for name in wanted:
        print(f"=== {name} ({time.strftime('%H:%M:%S')})", flush=True)
        entry = kg_track(scratch) if name == "kg" else onto_run(name, scratch)
        entry.update(measured=time.strftime("%Y-%m-%d %H:%M:%S %z"), git=git)
        result[name] = entry
        OUT.write_text(json.dumps(result, indent=1) + "\n")
        print(f"    {entry['wall_seconds'] / 60:.1f} min, peak {entry['max_rss_bytes'] / 2**30:.1f} GiB, "
              f"{entry['sources']} -> {entry['targets']}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
