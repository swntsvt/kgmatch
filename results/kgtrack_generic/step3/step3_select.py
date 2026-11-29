"""Step 3: prompt variants on validation questions only (rules in results/kgtrack_generic/step3_rules.md).

usage: step3_select.py VARIANT [VARIANT ...] [--text generic|names|curated]

Variants
  curated | generic | names    split routing, 3 own solved examples, one question per call, that wiki text
  none                         split routing, --text, no solved examples
  batch4                       split routing, --text, own examples, four questions per call
  ho-examples | ho-none        held-out (other-pairs) routing, --text, training pairs' examples or none
Answers are cached in kgmatch's LLM cache; results go to results/kgtrack_generic/step3/<variant>.json.
"""
import argparse
import json
import pickle
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

KGM = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(KGM))
from kgmatch.kg_llm import OllamaClient, instance_rules, parse_choice, question_block, system_prompt  # noqa: E402
from kgmatch.kgtrack import (_wiki_domains, build_questions, discover_pairs, pair_prompts, prompt_config,  # noqa: E402
                             wiki_descriptions)

OUT = KGM / "results/kgtrack_generic"
SD = OUT / "state"
RES = OUT / "step3"
RES.mkdir(exist_ok=True)
EPISODE = re.compile(r" Season \d+ \d+$")
BATCH = {"type": "object", "properties": {"answers": {"type": "array", "items": {
    "type": "object", "properties": {"question": {"type": "integer"}, "choice": {"type": "integer"}},
    "required": ["question", "choice"]}}}, "required": ["answers"]}

ap = argparse.ArgumentParser()
ap.add_argument("variants", nargs="+")
ap.add_argument("--text", default="generic", choices=("generic", "names", "curated"))
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--tag", default="", help="suffix for the result files (e.g. _labelfree)")
a = ap.parse_args()

client = OllamaClient("gemma4:26b", cache_path=KGM / ".cache/llm_kg_gemma4_26b.jsonl", workers=a.workers)
client.check()
memo = {}
pairs = discover_pairs()
data = {}
for p in pairs:
    st = pickle.load((SD / f"{p}.pkl").open("rb"))
    ex = pickle.load((SD / f"{p}.desc.pkl").open("rb"))
    data[p] = (st, ex)
routing = {"split": pickle.load((SD / "routing.pkl").open("rb")),
           "held-out": pickle.load((SD / "routing.other-pairs.pkl").open("rb"))}


def wiki_text(text, st):
    args = SimpleNamespace(prompt_text=text, out=str(OUT))
    wikis = {} if text == "curated" else wiki_descriptions(args, st["cfg"], _wiki_domains(st), client, memo)
    return prompt_config(st["cfg"], text, wikis)


def own_questions(p, text, demos=None):
    st, ex = data[p]
    return build_questions(st, ex, routing["split"][p], wiki_text(text, st), any_rank=text != "curated", demos=demos)


# the same split-setting question set for every variant: leave out every variant's solved examples
excluded = {}
for p in pairs:
    excluded[p] = {d["source"] for text in ("curated", "generic", "names") for d in own_questions(p, text)["demos"]}
json.dump(memo, (OUT / "wiki_profiles.json").open("w"), indent=1, sort_keys=True)


def labelled(p, q, held_out=False):
    """(kind, source, candidates, answer, prompt) of the pair's validation reference questions."""
    st, _ = data[p]
    gold, val = st["gold"], st["val"]
    jobs = [("page", s, c) for s, c in q["inst_jobs"]] + [("anchor", s, c) for s, c in q["anchor_jobs"]]
    out = []
    for (kind, s, c), prompt in zip(jobs, q["page_prompts"]):
        if s in val and s in gold and (held_out or s not in excluded[p]):
            out.append((kind, s, c, next((i for i, t in enumerate(c, 1) if t in gold[s]), 0), prompt))
    return out


def batch_prompt(pcfg, demos, items, desc):
    solved = ""
    if demos:
        solved = "Solved examples:\n\n" + "\n\n".join(
            f"Example {k}:\n{question_block(d.get('cfg', pcfg), d['source'], d['candidates'], d.get('desc', desc))}"
            f"\nAnswer: {{\"question\": {k}, \"choice\": {d['answer']}}}" for k, d in enumerate(demos, 1)) + "\n\n"
    qs = "\n\n".join(f"Question {k}:\n{question_block(pcfg, s, c, desc)}" for k, (_, s, c, _, _) in enumerate(items, 1))
    return (f"{instance_rules(pcfg)}Answer every question independently. Reply in JSON: "
            f"{{\"answers\": [{{\"question\": <number>, \"choice\": <candidate number or 0>}}, ...]}}\n\n"
            f"{solved}Questions:\n\n{qs}")


def ask_single(items):
    calls0, t0 = client.calls, time.perf_counter()
    raw = client.ask_all([prompt for *_, prompt in items], label="questions", log=lambda *x: print(*x, flush=True))
    return [parse_choice(r, len(c)) for (_, _, c, _, _), r in zip(items, raw)], client.calls - calls0, time.perf_counter() - t0


def run(variant):
    rows, new_calls, seconds = [], 0, 0.0
    for p in pairs:
        st, ex = data[p]
        if variant in ("curated", "generic", "names"):
            items = labelled(p, own_questions(p, variant))
        elif variant == "none":
            items = labelled(p, own_questions(p, a.text, demos=[]))
        elif variant == "batch4":
            q = own_questions(p, a.text)
            items = labelled(p, q)
        else:  # held-out routing
            args = SimpleNamespace(prompt_text=a.text, out=str(OUT), train_on="other-pairs",
                                   demos="other-pairs" if variant == "ho-examples" else "none")
            pcfg, demos = pair_prompts(args, st, routing["held-out"][p], client, memo)
            q = build_questions(st, ex, routing["held-out"][p], pcfg, any_rank=a.text != "curated", demos=demos)
            items = labelled(p, q, held_out=True)
        if variant == "batch4":
            pcfg = wiki_text(a.text, st)
            groups = [items[i:i + 4] for i in range(0, len(items), 4)]
            jobs = [(system_prompt(pcfg), batch_prompt(pcfg, q["demos"], g, ex["desc"])) for g in groups]
            calls0, t0 = client.calls, time.perf_counter()
            with ThreadPoolExecutor(a.workers) as pool:
                raws = list(pool.map(lambda j: client.ask(j[0], j[1], BATCH), jobs))
            new_calls += client.calls - calls0
            seconds += time.perf_counter() - t0
            choices = []
            for g, r in zip(groups, raws):
                try:
                    got = {x["question"]: x["choice"] for x in json.loads(r)["answers"]}
                except (ValueError, KeyError, TypeError):
                    got = {}
                for k, it in enumerate(g, 1):
                    v = got.get(k)
                    choices.append(None if v is None else (v if 0 <= v <= len(it[2]) else 0))
        else:
            choices, n, sec = ask_single(items)
            new_calls += n
            seconds += sec
        labels = ex["labels"]
        for (kind, s, c, ans, _), ch in zip(items, choices):
            gold_label = labels.get(c[ans - 1], "") if ans else ""
            rows.append({"pair": p, "kind": kind, "source": s, "answer": ans, "choice": ch, "right": ch == ans,
                         "episode": bool(EPISODE.search(gold_label))})
        print(f"{variant} {p}: {sum(r['right'] for r in rows if r['pair'] == p)}/"
              f"{sum(1 for r in rows if r['pair'] == p)} right", flush=True)
    n = len(rows)
    summary = {"variant": variant, "text": a.text if variant not in ("curated", "generic", "names") else variant,
               "questions": n, "right": sum(r["right"] for r in rows), "accuracy": sum(r["right"] for r in rows) / n,
               "unreadable": sum(r["choice"] is None for r in rows), "new_calls": new_calls,
               # per question, not per call (a batch call answers four)
               "seconds_per_new_question": seconds / max(new_calls * (4 if variant == "batch4" else 1), 1),
               "rows": rows}
    (RES / f"{variant}{a.tag}.json").write_text(json.dumps(summary, indent=1))
    print(f"== {variant}: {summary['right']}/{n} = {summary['accuracy']:.3f}; {new_calls} new calls, "
          f"{summary['seconds_per_new_question']:.2f} s per new question", flush=True)


for v in a.variants:
    run(v)
print("STEP3 DONE", " ".join(a.variants), flush=True)
