"""Run the paper's KG-track runs with the frozen settings in configs/kgtrack_paper.json.

Each run is one `python -m kgmatch.kgtrack` call built from the config's common arguments and the
run's own. Before and after each run, `<out>/run_info.<run>.json` records the arguments, the
code version (git commit, tag, uncommitted changes), the Ollama version and model digest, the
Python packages, the start and end times and the exit code.

usage: kgtrack_paper.py [RUN ...]    (default: every run in the config, in order)
       kgtrack_paper.py --print-args RUN
"""
import json
import subprocess
import sys
import time
import urllib.request
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs" / "kgtrack_paper.json"
PACKAGES = ("numpy", "scipy", "scikit-learn", "torch", "sentence-transformers", "pyoxigraph")


def run_args(config: dict, run: str) -> list[str]:
    return config["common_args"] + config["runs"][run]["args"]


def git(*cmd: str) -> str:
    out = subprocess.run(["git", *cmd], cwd=ROOT, capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else ""


def ollama_info(host: str, model: str) -> dict:
    def get(path):
        try:
            with urllib.request.urlopen(host + path, timeout=10) as r:
                return json.load(r)
        except OSError:
            return {}
    digest = next((m.get("digest") for m in get("/api/tags").get("models", []) if m.get("name") == model), None)
    return {"version": get("/api/version").get("version"), "model": model, "digest": digest}


def provenance(config: dict, run: str, args: list[str]) -> dict:
    return {
        "run": run, "config": str(CONFIG.relative_to(ROOT)), "args": args,
        "git": {"commit": git("rev-parse", "HEAD"), "describe": git("describe", "--tags", "--always", "--dirty"),
                "uncommitted": git("status", "--porcelain", "--untracked-files=no").splitlines()},
        "ollama": ollama_info("http://localhost:11434", args[args.index("--llm-model") + 1]),
        "python": sys.version.split()[0],
        "packages": {p: metadata.version(p) for p in PACKAGES},
    }


def main(argv: list[str]) -> int:
    config = json.loads(CONFIG.read_text())
    if argv[:1] == ["--print-args"]:
        print(" ".join(run_args(config, argv[1])))
        return 0
    runs = argv or list(config["runs"])
    unknown = [r for r in runs if r not in config["runs"]]
    if unknown:
        sys.exit(f"unknown run(s) {unknown}; the config has {list(config['runs'])}")
    status = 0
    for run in runs:
        args = run_args(config, run)
        out = ROOT / args[args.index("--out") + 1]
        out.mkdir(parents=True, exist_ok=True)
        info_path = out / f"run_info.{run}.json"
        info = provenance(config, run, args)
        if info["git"]["uncommitted"]:
            print(f"warning: uncommitted changes to tracked files: {info['git']['uncommitted']}", flush=True)
        info["started"] = time.strftime("%Y-%m-%d %H:%M:%S %z")
        info_path.write_text(json.dumps(info, indent=1))
        print(f"=== run {run}: python -m kgmatch.kgtrack {' '.join(args)}", flush=True)
        tick = time.time()
        code = subprocess.run([sys.executable, "-u", "-m", "kgmatch.kgtrack", *args], cwd=ROOT).returncode
        info.update(finished=time.strftime("%Y-%m-%d %H:%M:%S %z"), minutes=round((time.time() - tick) / 60, 1),
                    exit_code=code)
        info_path.write_text(json.dumps(info, indent=1))
        print(f"=== RUN {'DONE' if code == 0 else 'FAILED'} {run} (exit {code}, {info['minutes']} min)", flush=True)
        status = status or code
    print("=== ALL RUNS DONE" if status == 0 else "=== RUNS FINISHED WITH ERRORS", flush=True)
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
