"""Check that the running Ollama server reproduces the frozen runs' LLM answers.

Every frozen run used Ollama 0.40.16. Homebrew later moved to 0.40.19, which cannot load gemma4, so
the reruns use a 0.40.16 build unpacked outside Homebrew (plan.md, execution notes). This script
re-asks a random sample (seed 0) of questions the frozen runs asked, with the answer cache off, and
compares each new answer with the cached one: identical text, and the same choice.

  ontology  frozen close calls of Anatomy and NCIt->DOID 2024, prompts rebuilt as r1_all_llm.py
            does (frozen arguments, frozen solved examples)
  KG        frozen page questions of the split run, prompts rebuilt as r3_kg_all_llm.py does

usage: engine_check.py [--n N] [--parts ontology kg]
       -> results/review_runs/engine_check/engine_check.<version>.json (parts run now replace earlier ones)
"""
import argparse
import json
import pickle
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from kgmatch import kgtrack, pipeline  # noqa: E402
from kgmatch.kg_llm import OllamaClient  # noqa: E402
from kgmatch.phase3_llm import OllamaJudge, build_prompt  # noqa: E402
import r1_all_llm as r1  # noqa: E402
import r3_kg_all_llm as r3  # noqa: E402

OUT = HERE / "engine_check"


def choice(answer: str):
    try:
        return json.loads(answer).get("choice")
    except (ValueError, AttributeError):
        return None


def compare(name: str, keys: list[str], cached: dict, fresh: list[str]) -> dict:
    same_text = [cached[k] == a for k, a in zip(keys, fresh)]
    same_choice = [choice(cached[k]) == choice(a) for k, a in zip(keys, fresh)]
    differ = [{"key": k, "cached": cached[k], "new": a} for k, a, s in zip(keys, fresh, same_text) if not s]
    res = {"asked": len(keys), "identical_text": sum(same_text), "same_choice": sum(same_choice),
           "differing": differ[:10]}
    print(f"{name}: {res['identical_text']}/{len(keys)} identical, {res['same_choice']}/{len(keys)} same choice",
          flush=True)
    return res


def ontology(run: str, n: int, stamp: str) -> dict:
    info, _, rows, m = r1.frozen(run)
    a = info["args"]
    i = a.index("--out")
    args = pipeline.parse_args(a[:i] + a[i + 2:] + ["--out", str(OUT / run / "prepare")])
    st = pipeline.prepare(args)
    sources, targets, routes, shortlist = st["sources"], st["targets"], st["routes"], st["shortlist"]
    assert all(routes[s] == rows[s]["route"] for s in rows), "routes differ from the frozen run"
    demos = pipeline.pick_demos(st["val"], st["gold"], routes, shortlist, sources, targets, args.seed)
    assert [d[0].uri for d in demos] == m["demos"]
    common = dict(source_name=args.source_name, target_name=args.target_name, domain=args.domain,
                  qualifiers=args.qualifiers, extra_rules=args.llm_rules, tiebreak_rules=args.tiebreak_rules,
                  biomedical=args.biomedical, ignore=args.ignore_rule, demos=demos)
    frozen_judge = OllamaJudge(args.llm_model, host=args.ollama_host, workers=args.llm_workers,
                               cache_path=Path(args.cache_dir) / f"llm_{args.llm_model.replace(':', '_')}.jsonl", **common)
    fresh = OllamaJudge(args.llm_model, host=args.ollama_host, workers=args.llm_workers,
                        cache_path=OUT / f"{run}.{stamp}.jsonl", **common)
    asked = sorted(s for s in sources if routes[s] == "llm")
    pick = sorted(np.random.default_rng(0).choice(len(asked), size=min(n, len(asked)), replace=False))
    prompts = [build_prompt(sources[asked[j]], [targets[c.target] for c in shortlist[asked[j]]], fresh.source_name,
                            fresh.target_name, fresh.qualifiers, fresh.extra_rules, fresh.ignore, fresh.demos)
               for j in pick]
    keys = [r1.hashlib.sha256(f"{fresh.model}\x00{fresh.system_prompt}\x00{p}".encode()).hexdigest() for p in prompts]
    assert all(k in frozen_judge._cache for k in keys), "a sampled frozen question is not in the cache"
    with ThreadPoolExecutor(max_workers=args.llm_workers) as pool:
        answers = list(pool.map(fresh._ask, prompts))
    return compare(run, keys, frozen_judge._cache, answers)


def kg(pair: str, n: int, stamp: str) -> dict:
    _, args = r3.frozen_args(OUT / "kg")
    with (r3.FROZEN / "state" / "routing.pkl").open("rb") as fh:
        routing = pickle.load(fh)[pair]
    state, extra = kgtrack.load_pair(r3.FROZEN / "state", pair)
    m = json.loads((r3.FROZEN / pair / "metrics.json").read_text())
    pcfg, _ = kgtrack.pair_prompts(args, state, routing, None, {})
    q0 = kgtrack.build_questions(state, extra, routing, pcfg, any_rank=args.prompt_text != "curated")
    assert [d["source"] for d in q0["demos"]] == m["demos"]
    cache = Path(args.cache_dir) / f"llm_kg_{args.llm_model.replace(':', '_')}.jsonl"
    frozen_client = OllamaClient(args.llm_model, host=args.ollama_host, workers=args.workers, cache_path=cache)
    fresh = OllamaClient(args.llm_model, host=args.ollama_host, workers=args.workers,
                         cache_path=OUT / f"{pair}.{stamp}.jsonl")
    fresh.check()  # sets think=False for a thinking model, as the frozen run's client did
    jobs = q0["page_prompts"]
    pick = sorted(np.random.default_rng(0).choice(len(jobs), size=min(n, len(jobs)), replace=False))
    sample = [jobs[j] for j in pick]
    keys = [fresh.key(s, p) for s, p in sample]
    assert all(k in frozen_client._cache for k in keys), "a sampled frozen question is not in the cache"
    answers = fresh.ask_all(sample, label=pair, log=lambda *_: None)
    return compare(pair, keys, frozen_client._cache, answers)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--parts", nargs="+", choices=("ontology", "kg"), default=["ontology", "kg"])
    opt = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    version = requests.get("http://localhost:11434/api/version", timeout=10).json()["version"]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = OUT / f"engine_check.{version}.json"
    res = json.loads(path.read_text()) if path.exists() else {"ollama_version": version}
    for run in ("anatomy", "ncit-doid-2024") if "ontology" in opt.parts else ():
        res[run] = {**ontology(run, opt.n, stamp), "stamp": stamp}
    for pair in ("starwars-swtor", "starwars-swg") if "kg" in opt.parts else ():
        res[pair] = {**kg(pair, opt.n // 2, stamp), "stamp": stamp}
    path.write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
