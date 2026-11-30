"""Ontology pipeline, step 2: choose the encoder, prompt text, "ignore" wording and solved
examples on validation questions, applying the rules in step2_rules.md mechanically.

Runs D4 (encoder, no LLM), then D1, D2 and D3 in order. Each LLM variant answers the same
validation questions (close calls with a reference target, the solved-example sources
removed) on the two Bio-ML tasks, which decide, and on Anatomy, a check only. Answers are
cached in .cache/, so a rerun is free.

usage: step2_select.py     -> answers/*.json, step2_summary.json, printed tables (needs Ollama)
"""
import copy
import json
import sys
from pathlib import Path

import numpy as np

KGM = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KGM))
from kgmatch import evaluation as ev  # noqa: E402
from kgmatch.phase3_llm import OllamaJudge  # noqa: E402
from kgmatch.pipeline import parse_args, pick_demos, prepare, set_prompt_text  # noqa: E402

HERE = Path(__file__).resolve().parent
DECIDING, CHECK = ("ncit-doid", "neoplas"), ("anatomy",)
ENCODERS = ("BAAI/bge-large-en-v1.5", "FremyCompany/BioLORD-2023")
SIMPLEST_FIRST = ("placeholder", "names", "generic")
summary = {"rules": "step2_rules.md"}


def log(*a):
    print(*a, flush=True)


def task_args(task, encoder):
    return parse_args(["--preset", task, "--string-rules", "generic", "--embedding-model", encoder,
                       "--out", str(HERE / "runs" / task)])


def hits1(st):
    vs = [s for s in st["val"] if s in st["gold"]]
    return ev.recall_at_k({s: [c.target for c in cs] for s, cs in st["ranked"].items()}, st["gold"], vs, 1)


# D4: encoder per preset (no LLM) ----------------------------------------------------------
summary["D4"], states = {}, {}
for task in DECIDING + CHECK:
    scores = {}
    for enc in ENCODERS:
        a = task_args(task, enc)
        a.no_llm = True
        scores[enc] = hits1(prepare(a))
    chosen = max(ENCODERS, key=lambda e: (scores[e], e == ENCODERS[0]))  # a tie goes to bge-large
    summary["D4"][task] = {"hits_at_1": scores, "chosen": chosen}
    log(f"D4 {task}: validation Hits@1 " + ", ".join(f"{e.split('/')[-1]} {v:.4f}" for e, v in scores.items())
        + f" -> {chosen}")
    args = task_args(task, chosen)
    st = prepare(args)
    demos = pick_demos(st["val"], st["gold"], st["routes"], st["shortlist"], st["sources"], st["targets"], args.seed)
    used = {d[0].uri for d in demos}
    qs = [s for s in sorted(st["val"]) if st["routes"][s] == "llm" and s in st["gold"] and s not in used]
    states[task] = {"args": args, "st": st, "demos": demos, "questions": qs}
    summary.setdefault("questions", {})[task] = {"n": len(qs), "demos": sorted(used)}
    log(f"   {task}: {len(qs)} questions, solved examples {[ (d[0].label, d[2]) for d in demos]}")


# LLM variants -----------------------------------------------------------------------------
answers = {}  # variant -> task -> list of right (bool), in question order


def name(style, ignore, demos):
    return f"{style}|{ignore}|{'own examples' if demos else 'no examples'}"


def run_variant(style, ignore, use_demos):
    key = name(style, ignore, use_demos)
    if key in answers:
        return key
    answers[key] = {}
    for task, t in states.items():
        args, st = t["args"], t["st"]
        a = copy.copy(args)
        a.prompt_text, a.no_llm = style, False
        for k in ("source_name", "target_name", "domain", "qualifiers", "tiebreak_rules"):
            setattr(a, k, None)
        set_prompt_text(a, st["sources"], st["targets"], st["cache_dir"], st["out_dir"])
        judge = OllamaJudge(args.llm_model, host=args.ollama_host, workers=args.llm_workers,
                            cache_path=Path(args.cache_dir) / f"llm_{args.llm_model.replace(':', '_')}.jsonl",
                            source_name=a.source_name, target_name=a.target_name, domain=a.domain,
                            qualifiers=a.qualifiers, extra_rules=(), tiebreak_rules=a.tiebreak_rules,
                            biomedical=a.biomedical, ignore=ignore, demos=t["demos"] if use_demos else [])
        judge.check()
        sl, gold, src, tgt = st["shortlist"], st["gold"], st["sources"], st["targets"]
        dec = judge.decide_all([(src[s], sl[s]) for s in t["questions"]], tgt)
        rows = []
        for s in t["questions"]:
            pick = dec[s].target
            right = (pick in gold[s]) if pick else not any(c.target in gold[s] for c in sl[s])
            rows.append({"source": s, "choice": pick, "right": bool(right), "reason": dec[s].reason})
        answers[key][task] = [r["right"] for r in rows]
        out = HERE / "answers" / f"{task}__{key.replace('|', '__').replace(' ', '_')}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"variant": key, "task": task, "prompt_text": {
            k: getattr(a, k) for k in ("source_name", "target_name", "domain", "qualifiers", "biomedical")},
            "rows": rows}, indent=1))
    acc = {task: float(np.mean(v)) for task, v in answers[key].items()}
    acc["pooled"] = pooled(key)
    summary.setdefault("variants", {})[key] = acc
    log(f"VARIANT {key}: pooled {acc['pooled']:.4f}  " + "  ".join(f"{k} {v:.4f}" for k, v in acc.items() if k != "pooled"))
    return key


def pooled(key):
    return float(np.mean(np.concatenate([answers[key][t] for t in DECIDING])))


def diff(a, b, n_boot=1000):
    """b - a over the deciding tasks' questions, with a paired bootstrap 95% interval."""
    x = np.concatenate([answers[a][t] for t in DECIDING]).astype(float)
    y = np.concatenate([answers[b][t] for t in DECIDING]).astype(float)
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(x), (n_boot, len(x)))
    d = (y[idx] - x[idx]).mean(1)
    return {"diff": float(y.mean() - x.mean()), "ci": [float(v) for v in np.percentile(d, [2.5, 97.5])]}


# D1: prompt text -------------------------------------------------------------------------
d1 = {s: run_variant(s, "fixed", False) for s in SIMPLEST_FIRST}
cur = run_variant("curated", "fixed", False)
best = max(pooled(k) for k in d1.values())
choice1 = next(s for s in SIMPLEST_FIRST if pooled(d1[s]) >= best - 0.01)
summary["D1"] = {"chosen": choice1, "vs_curated": diff(d1[choice1], cur),
                 "pairs": {f"{a} -> {b}": diff(d1[a], d1[b]) for a in SIMPLEST_FIRST for b in SIMPLEST_FIRST if a < b},
                 "curated_more_than_3_points_better": pooled(cur) - pooled(d1[choice1]) > 0.03}
log(f"D1 -> {choice1}  {summary['D1']}")

# D2: ignore wording ----------------------------------------------------------------------
neutral = run_variant(choice1, "neutral", False)
fixed = d1[choice1]
choice2 = "fixed" if pooled(fixed) - pooled(neutral) > 0.01 else "neutral"
summary["D2"] = {"chosen": choice2, "neutral_minus_fixed": diff(fixed, neutral)}
log(f"D2 -> {choice2}  {summary['D2']}")

# D3: solved examples ---------------------------------------------------------------------
base = name(choice1, choice2, False)
own = run_variant(choice1, choice2, True)
choice3 = "own" if pooled(own) - pooled(base) > 0.01 else "none"
summary["D3"] = {"chosen": choice3, "own_minus_none": diff(base, own)}
log(f"D3 -> {choice3}  {summary['D3']}")

summary["chosen"] = {"--prompt-text": choice1, "--ignore-rule": choice2, "--demos": choice3,
                     "--embedding-model": {t: summary["D4"][t]["chosen"] for t in summary["D4"]}}
(HERE / "step2_summary.json").write_text(json.dumps(summary, indent=1))
log("CHOSEN", json.dumps(summary["chosen"]))
log("STEP2 DONE")
