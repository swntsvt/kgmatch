"""R5 of plan.md: the frozen ontology runs with other seeds.

Each run is the frozen run's own command (run_info.<task>.json) with only --seed and --out
changed, plus --no-llm for R5(a). The seed draws the validation split (Anatomy: 20% of the
source classes; Bio-ML: which unmatched source classes join the training reference's sources in
validation) and, with the LLM, the solved examples. The shared caches are used as in the frozen
runs, so embeddings are reused; with a new split the solved examples change, so every LLM
question is new.

usage: r5_seeds.py MODE TASK SEED [SEED ...]        MODE: no-llm | llm
writes results/review_runs/r5/<MODE>/<TASK>/seed<SEED>/ (the pipeline's outputs, its log and
run_info.json)
"""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TASKS = ("anatomy", "ncit-doid-2024", "neoplas-2024", "omim-ordo-2024", "pharm-2024", "body-2024")


def command(task: str, seed: int, mode: str, out: Path) -> list[str]:
    a = json.loads((ROOT / "results" / "ontology_paper" / f"run_info.{task}.json").read_text())["args"]
    i = a.index("--out")
    a = a[:i] + a[i + 2:]
    j = a.index("--seed")
    a = a[:j] + a[j + 2:] + ["--seed", str(seed)]
    return a + (["--no-llm"] if mode == "no-llm" else []) + ["--out", str(out)]


def main(argv: list[str]) -> None:
    if len(argv) < 4 or argv[1] not in ("no-llm", "llm") or argv[2] not in TASKS:
        sys.exit(__doc__)
    mode, task, seeds = argv[1], argv[2], [int(x) for x in argv[3:]]
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    for seed in seeds:
        out = ROOT / "results" / "review_runs" / "r5" / mode / task / f"seed{seed}"
        out.mkdir(parents=True, exist_ok=True)
        args = command(task, seed, mode, out)
        started, tick = time.strftime("%Y-%m-%d %H:%M:%S %z"), time.perf_counter()
        with (out / "run.log").open("w") as log:
            code = subprocess.run([sys.executable, "-u", "-m", "kgmatch", *args], cwd=ROOT, stdout=log,
                                  stderr=subprocess.STDOUT).returncode
        seconds = time.perf_counter() - tick
        (out / "run_info.json").write_text(json.dumps({
            "task": task, "mode": mode, "seed": seed, "args": args, "git": git, "started": started,
            "finished": time.strftime("%Y-%m-%d %H:%M:%S %z"), "seconds": round(seconds, 1), "exit": code},
            indent=1) + "\n")
        print(f"{mode} {task} seed {seed}: exit {code} in {seconds / 60:.1f} min", flush=True)
        if code:
            sys.exit(code)


if __name__ == "__main__":
    main(sys.argv)
