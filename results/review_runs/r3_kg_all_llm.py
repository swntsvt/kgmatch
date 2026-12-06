"""R3 of plan.md: the KG track's frozen split run with the router switched off.

Loads the frozen split run's state, routing and prompt settings (results/kgtrack_generic) and
runs kgtrack.match_pair, the frozen run's own match step, in two variants:

  frozen      the frozen routing, solved examples chosen as in the frozen run; must equal the
              frozen metrics.json exactly (every answer from the cache)
  router-off  anchors and the anchor check kept; no auto-accept and no reject cut: every
              non-anchored page with candidates goes to the LLM with its top 5, with the frozen
              run's solved examples (so the frozen questions keep identical prompts)

Variant (c) of the plan (anchored pages asked too) is not here: the pair scorer ranks
candidates only for non-anchored pages (kg_pairs.prepare_pair builds pair features for open
queries only), so anchored pages have no top-5 list to ask about.

usage: r3_kg_all_llm.py VARIANT PAIR [PAIR ...] [--dry]
  --dry   no LLM call: check the solved examples and count cached and new questions
writes results/review_runs/r3/<VARIANT>/<PAIR>/ (match_pair's outputs) and run_info.<PAIR>.json
"""
import argparse
import json
import pickle
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from kgmatch import kgtrack  # noqa: E402
from kgmatch.kg_llm import OllamaClient  # noqa: E402

FROZEN = ROOT / "results" / "kgtrack_generic"
OUT = ROOT / "results" / "review_runs" / "r3"


def frozen_args(out: Path):
    a = json.loads((FROZEN / "run_info.split.json").read_text())["args"]
    i = a.index("--out")
    return a, kgtrack.parse_args(a[:i] + a[i + 2:] + ["--out", str(out), "--stage", "match"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("variant", choices=("frozen", "router-off"))
    ap.add_argument("pairs", nargs="+", choices=kgtrack.discover_pairs())
    ap.add_argument("--dry", action="store_true")
    opt = ap.parse_args()
    out = OUT / opt.variant
    a, args = frozen_args(out)
    assert args.train_on == "split" and kgtrack.demo_kind(args) == "own" and not args.limit_llm
    with (FROZEN / "state" / "routing.pkl").open("rb") as fh:
        routing_all = pickle.load(fh)
    client = OllamaClient(args.llm_model, host=args.ollama_host, workers=args.workers,
                          cache_path=Path(args.cache_dir) / f"llm_kg_{args.llm_model.replace(':', '_')}.jsonl")
    if not opt.dry:
        client.check()
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    for pair in opt.pairs:
        state, extra = kgtrack.load_pair(FROZEN / "state", pair)
        routing = routing_all[pair]
        m = json.loads((FROZEN / pair / "metrics.json").read_text())
        pcfg, demos = kgtrack.pair_prompts(args, state, routing, None, {})
        assert demos is None  # own solved examples: chosen from the frozen routing below
        q0 = kgtrack.build_questions(state, extra, routing, pcfg, any_rank=args.prompt_text != "curated")
        assert [d["source"] for d in q0["demos"]] == m["demos"], f"{pair}: solved examples differ from the frozen run's"
        if opt.variant == "frozen":
            routing_v, demos_v = routing, None
        else:
            routing_v = {**routing, "llm": sorted(s for s, c in routing["ranked"].items() if c), "accepted": {},
                         "rejected": 0}
            demos_v = q0["demos"]
        q = kgtrack.build_questions(state, extra, routing_v, pcfg, any_rank=args.prompt_text != "curated",
                                    demos=demos_v)
        assert [d["source"] for d in q["demos"]] == m["demos"]
        jobs = q["page_prompts"] + q["schema_prompts"]
        cached = sum(client.key(s, p) in client._cache for s, p in jobs)
        frozen_keys = {client.key(s, p) for s, p in q0["page_prompts"] + q0["schema_prompts"]}
        reused = sum(client.key(s, p) in frozen_keys for s, p in jobs)
        print(f"{opt.variant} {pair}: {len(q['inst_jobs'])} page questions (frozen {len(q0['inst_jobs'])}), "
              f"{len(q['anchor_jobs'])} anchor checks, {len(q['schema_jobs'])} class/property questions; "
              f"{cached} of {len(jobs)} cached ({reused} with the frozen run's exact prompts), "
              f"{len(jobs) - cached} new", flush=True)
        if opt.dry:
            continue
        started = time.strftime("%Y-%m-%d %H:%M:%S %z")
        tick = time.perf_counter()
        mv = kgtrack.match_pair(args, pair, state, extra, routing_v, client, pcfg, demos_v)
        seconds = time.perf_counter() - tick
        if opt.variant == "frozen":
            same = mv["instances"] == m["instances"] and mv["schema"] == m["schema"]
            print(f"frozen {pair}: metrics {'equal' if same else 'DIFFER from'} the frozen run's", flush=True)
            assert same, f"{pair}: the replay does not reproduce the frozen metrics"
        (out / f"run_info.{pair}.json").write_text(json.dumps({
            "variant": opt.variant, "pair": pair, "frozen_args": a, "git": git, "llm_model": args.llm_model,
            "started": started, "finished": time.strftime("%Y-%m-%d %H:%M:%S %z"), "seconds": round(seconds, 1),
            "questions": len(jobs), "cached_before": cached, "new_calls": mv["llm"]["new_calls"]}, indent=1) + "\n")
        del state, extra


if __name__ == "__main__":
    main()
