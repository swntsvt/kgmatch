"""OAEI Knowledge Graph track (v4): match classes, properties and wiki pages of the track's wiki pairs.

    prepare  per pair: load both wikis, Phase 1 candidates and anchors, Phase 2 dense
             scores, link-based candidates and pair features      -> <out>/state/<pair>.pkl
    route    pooled pair scorer and router over all five pairs; per pair: accept, reject
             (2% budget) or send to the LLM                         -> <out>/state/routing.pkl
    match    per pair: LLM on the routed pages, the anchor checks and every class and
             property; 1:1 assembly, OAEI alignment, metrics, report -> <out>/<pair>/

The pairs are the track's reference files; each names the two wiki dumps it joins. Pages
are queried from the smaller wiki (fewer pages), and the reference's direction is read
from which wiki its first entities belong to. Nothing is configured per dataset: the
prompts name each wiki by its address (``--prompt-text names``, chosen on validation
questions over hand-written and LLM-written descriptions). The pooled models need every pair's state, so ``route`` runs
on all pairs together; ``prepare`` and ``match`` can run pair by pair. LLM answers and
embeddings are cached, so an interrupted run resumes where it stopped.

    python -m kgmatch.kgtrack --stage all
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import pickle
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from kgmatch.anchors import anchor_candidates, combine
from kgmatch.kg_curated import curated_text
from kgmatch.kg_llm import (LOOKALIKES, PROFILE_SCHEMA, PROFILE_SYSTEM, QUALIFIER_EXAMPLE, OllamaClient, describe_page,
                            describe_schema, instance_prompt, parse_choice, parse_profile, pick_demos, profile_prompt,
                            schema_prompt, schema_system_prompt, system_prompt)
from kgmatch.kg_loader import KG_ROOT, domain_of, load_wiki, name_from_domain, wiki_sample
from kgmatch.kg_pairs import (SHORTLIST, judged, kg_eval, label_free_thresholds, prepare_pair, route_held_out,
                              route_pairs)
from kgmatch.ontology import load_reference, write_alignment
from kgmatch.phase1_candidates import generate_candidates
from kgmatch.phase2_embeddings import DEFAULT_MODEL as EMBEDDING_MODEL
from kgmatch.phase2_embeddings import Encoder

PROJECT = Path(__file__).resolve().parents[1]
LLM_MODEL = "gemma4:26b"  # local copy = gemma4:26b-a4b-it-q4_K_M (see README)
SEC_PER_CALL = 1.07  # gemma4:26b, settled prompt, 4 parallel requests (measured)

PROMPT_TEXT = ("generic", "names", "curated")
# where the scorer, router, thresholds, solved examples and anchor-check decision learn from:
#   split            every pair's own validation split (20% of its reference), pooled
#   other-pairs      the other pairs' full references only, never the pair's own labels
#   unrelated-pairs  as other-pairs, also leaving out every pair that shares a wiki with it
TRAIN_ON = ("split", "other-pairs", "unrelated-pairs")


def log(*parts) -> None:
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def discover_pairs(root: Path = KG_ROOT) -> list[str]:
    """The track's test cases: one reference alignment file per wiki pair."""
    return sorted(p.stem for p in (Path(root) / "references").glob("*.rdf"))


def pair_wikis(pair: str, root: Path = KG_ROOT) -> tuple[str, str]:
    """The two wiki dumps that a reference file's name (``<wiki>-<wiki>``) joins."""
    names = sorted(p.stem for p in (Path(root) / "ontologies").glob("*.rdf"))
    found = [(a, b) for a in names for b in names if a != b and f"{a}-{b}" == pair]
    if len(found) != 1:
        raise ValueError(f"cannot tell which two wikis {pair!r} joins (candidates: {found})")
    return found[0]


def reference_reversed(ref: dict[str, set[str]], query_ids: set[str], target_ids: set[str]) -> bool:
    """True when the reference lists the target wiki's entities first."""
    return sum(1 for a in ref if a in target_ids) > sum(1 for a in ref if a in query_ids)


def orient(ref: dict[str, set[str]], reversed_: bool) -> dict[str, set[str]]:
    if not reversed_:
        return ref
    out: dict[str, set[str]] = {}
    for a, bs in ref.items():
        for b in bs:
            out.setdefault(b, set()).add(a)
    return out


def oriented_reference(pair: str, reversed_: bool, root: Path = KG_ROOT) -> dict[str, set[str]]:
    """The pair's reference as {query entity: {target entities}}."""
    return orient(load_reference(Path(root) / "references" / f"{pair}.rdf"), reversed_)


def state_dir(args) -> Path:
    return Path(args.out) / "state"


def entity_ids(wiki) -> set[str]:
    return set(wiki.instances) | set(wiki.classes) | set(wiki.properties)


def write_sample(sd: Path, wiki) -> None:
    (sd / f"wiki_{wiki.name}.sample.json").write_text(json.dumps(wiki_sample(wiki), indent=1))


def load_sample(sd: Path, name: str) -> dict:
    path = sd / f"wiki_{name}.sample.json"
    if not path.exists():
        sd.mkdir(parents=True, exist_ok=True)
        write_sample(sd, load_wiki(name))
    return json.loads(path.read_text())


# --------------------------------------------------------------------------- prepare


def stage_prepare(args) -> None:
    sd = state_dir(args)
    sd.mkdir(parents=True, exist_ok=True)
    for pair in args.pairs:
        if (sd / f"{pair}.pkl").exists() and not args.force:
            log(f"[prepare] {pair}: state exists, skipped (use --force to rebuild)")
            continue
        tick = time.perf_counter()
        # query from the smaller wiki; the reference's direction from where its entities live
        S, T = sorted((load_wiki(w) for w in pair_wikis(pair)), key=lambda w: (len(w.instances), w.name))
        ref = load_reference(Path(KG_ROOT) / "references" / f"{pair}.rdf")
        reversed_ = reference_reversed(ref, entity_ids(S), entity_ids(T))
        gold_all = orient(ref, reversed_)
        cfg = {"pair": pair, "source": S.name, "target": T.name, "reversed": reversed_,
               "source_pages": len(S.instances), "target_pages": len(T.instances)}
        log(f"[prepare] {pair}: {S.name} ({len(S.instances)} pages) -> {T.name} ({len(T.instances)} pages)"
            + (", reference lists the target first" if reversed_ else ""))
        for w in (S, T):
            write_sample(sd, w)
        dense = pair not in args.no_dense
        encoder = Encoder(args.embedding_model, cache_dir=Path(args.cache_dir) / "embeddings") if dense else None
        state = prepare_pair(S, T, gold_all, encoder, seed=args.seed, log=log)
        state.update(cfg=cfg, embedding_model=args.embedding_model if dense else None)

        needed_t = {t for _, t in state["keys"]} | set(state["anchors"].values()) | {
            t for alts in state["anchor_alts"].values() for t in alts}
        desc = {u: describe_page(S.instances[u], S.pages[u].abstract) for u in S.instances}
        desc.update({u: describe_page(T.instances[u], T.pages[u].abstract) for u in needed_t})
        labels = {u: S.instances[u].label for u in S.instances}
        labels.update({u: T.instances[u].label for u in needed_t})

        schema = {}
        for kind in ("class", "property"):
            Sk = S.classes if kind == "class" else S.properties
            Tk = T.classes if kind == "class" else T.properties
            gold_k = {s: {t for t in ts if t in Tk} for s, ts in gold_all.items() if s in Sk}
            schema[kind] = {
                "candidates": generate_candidates(Sk, Tk, top_k=SHORTLIST) if Sk and Tk else {},
                "exact": combine(anchor_candidates(Sk, Tk), ["exact label"]) if Sk and Tk else {},
                "desc": {**{u: describe_schema(e, S.examples.get(u, []), kind) for u, e in Sk.items()},
                         **{u: describe_schema(e, T.examples.get(u, []), kind) for u, e in Tk.items()}},
                "labels": {**{u: e.label for u, e in Sk.items()}, **{u: e.label for u, e in Tk.items()}},
                "gold": {s: ts for s, ts in gold_k.items() if ts},
                "n_source": len(Sk), "n_target": len(Tk),
            }
        state["seconds"] = time.perf_counter() - tick
        with (sd / f"{pair}.pkl").open("wb") as fh:
            pickle.dump(state, fh, protocol=pickle.HIGHEST_PROTOCOL)
        with (sd / f"{pair}.desc.pkl").open("wb") as fh:
            pickle.dump({"desc": desc, "labels": labels, "schema": schema}, fh, protocol=pickle.HIGHEST_PROTOCOL)
        log(f"[prepare] {pair}: done in {state['seconds'] / 60:.1f} min; {len(state['keys'])} candidate pairs, "
            f"{len(state['anchors'])} anchors ({len(state['flagged'])} flagged), "
            f"{len(schema['class']['candidates'])} classes, {len(schema['property']['candidates'])} properties")
        del S, T, state, desc, labels, schema
        gc.collect()


# --------------------------------------------------------------------------- route


def one_to_one(pred_conf: dict[str, tuple[str, float]]) -> dict[str, str]:
    out, used = {}, set()
    for s, (t, _) in sorted(pred_conf.items(), key=lambda kv: -kv[1][1]):
        if t not in used:
            used.add(t)
            out[s] = t
    return out


def bounds(state: dict, routing: dict, population: set[str] | None = None) -> dict:
    """No-LLM floor and perfect-LLM ceiling F1 on the test split (default) or another population."""
    anchors, gold = state["anchors"], state["gold"]
    test = state["test"] if population is None else population
    auto = one_to_one({**{s: (t, 9.0) for s, t in anchors.items()},
                       **{s: (t, 1.0) for s, t in routing["accepted"].items()}})
    ideal = dict(auto)
    for s in state["flagged"]:
        if s in gold and s in test and s in ideal:
            g = next((t for t in state["anchor_alts"][s] if t in gold[s]), None)
            if g:
                ideal[s] = g
    used = set(ideal.values())
    for s in routing["llm"]:
        if s in gold and s in test:
            g = next((t for t, _ in routing["ranked"][s][:SHORTLIST] if t in gold[s] and t not in used), None)
            if g:
                ideal[s] = g
                used.add(g)
    j = [judged(state, s, t) for s, t in auto.items() if s not in anchors and s in test]
    j = [x for x in j if x is not None]
    return {"accepted": len(routing["accepted"]), "accepted_test_judged": len(j),
            "accepted_test_precision": (sum(j) / len(j)) if j else None,
            "llm_calls": len(routing["llm"]), "anchor_checks": len(state["flagged"]),
            "floor_f1": kg_eval(auto, gold, state["gold_targets"], test)["f1"],
            "ceiling_f1": kg_eval(ideal, gold, state["gold_targets"], test)["f1"]}


def routing_path(args) -> Path:
    return state_dir(args) / ("routing.pkl" if args.train_on == "split" else f"routing.{args.train_on}.pkl")


def training_pairs(states: dict[str, dict], target: str, train_on: str) -> list[str]:
    """The pairs whose labels a held-out pair learns from."""
    def wikis(q):
        return {states[q]["cfg"]["source"], states[q]["cfg"]["target"]}

    others = [q for q in states if q != target]
    if train_on == "unrelated-pairs":
        others = [q for q in others if not wikis(q) & wikis(target)]
    return others


def demo_pool(states: dict[str, dict], extras: dict[str, dict], fold: dict[str, dict], train: list[str]) -> dict:
    """Solved examples for a held-out pair, picked from the training pairs' reference pages
    that their (out-of-fold) routing sends to the LLM or to the anchor check. One pick per
    example rule (``any_rank`` as in the generic prompt, ``first_run`` as in the first run);
    each example keeps its own pair's page descriptions and wiki names."""
    items, labels = [], {}
    for q in train:
        st, r, ex = states[q], fold[q], extras[q]
        short = shortlists(st, r)
        anchors = st["anchors"]
        alts = {s: [anchors[s]] + [t for t in st["anchor_alts"][s] if t != anchors[s]][:8] for s in st["flagged"]}
        for s, cands in [(s, [t for t, _ in short[s]]) for s in r["llm"]] + sorted(alts.items()):
            if s in st["gold"] and cands:
                items.append({"pair": q, "source": s, "candidates": cands,
                              "answer": next((i for i, t in enumerate(cands, 1) if t in st["gold"][s]), 0)})
                labels.update({u: ex["labels"].get(u, "") for u in [s, *cands]})
    out = {}
    for key, any_rank in (("any_rank", True), ("first_run", False)):
        picked = []
        for it in pick_demos(items, labels, any_rank=any_rank):
            q = it["pair"]
            cfg = states[q]["cfg"]
            picked.append({**it, "desc": {u: extras[q]["desc"][u] for u in [it["source"], *it["candidates"]]},
                           "wikis": {"pair": q, "source": cfg["source"], "target": cfg["target"]},
                           "domains": _wiki_domains(states[q])})
        out[key] = picked
    return out


def stage_route(args) -> None:
    sd = state_dir(args)
    pairs = discover_pairs()
    missing = [p for p in pairs if not (sd / f"{p}.pkl").exists()]
    if missing:
        sys.exit(f"route needs every pair's state; run --stage prepare first (missing: {', '.join(missing)})")
    tick = time.perf_counter()
    states, extras = {}, {}
    for p in pairs:
        with (sd / f"{p}.pkl").open("rb") as fh:
            states[p] = pickle.load(fh)
        with (sd / f"{p}.desc.pkl").open("rb") as fh:
            extras[p] = pickle.load(fh)
    if args.train_on == "split":
        log(f"[route] pooled scorer over {len(states)} pairs' validation splits, accept at "
            f"{args.accept_precision:.0%} precision, reject budget {args.budget:.0%}")
        routing = route_pairs(states, args.accept_precision, args.budget, log=log)
    else:
        missing = [p for p, st in states.items() if "rec_sources" not in st]
        if missing:
            sys.exit(f"--train-on {args.train_on} needs states from the current prepare stage; rebuild "
                     f"{', '.join(missing)} with --stage prepare --force")
        routing = {}
        for p in pairs:
            train = training_pairs(states, p, args.train_on)
            if not train:
                sys.exit(f"[route] {p}: no pair left to learn from with --train-on {args.train_on}")
            log(f"[route] {p}: scorer and router from {', '.join(train)} only; thresholds "
                + ("from its own scores (label-free)" if args.held_out_thresholds == "label-free"
                   else "from the same pairs"))
            fold = route_held_out(states, p, train, args.accept_precision, args.budget, log=log)
            r = fold[p]
            if args.held_out_thresholds == "label-free":
                r = label_free_thresholds(states[p], r, args.accept_precision, args.budget)
                log(f"  {p}: label-free: {len(r['accepted'])} accepted, {len(r['llm'])} to the LLM, "
                    f"{r['rejected']} rejected (mass < {r['reject_threshold']:.4f})")
            routing[p] = {**r, "demo_pool": demo_pool(states, extras, fold, train)}
    check, total = {}, 0
    for p, st in states.items():
        schema = extras[p]["schema"]
        n_schema = sum(1 for k in schema for s, c in schema[k]["candidates"].items() if c and s not in schema[k]["exact"])
        every = bounds(st, routing[p], st["val"] | st["test"])
        check[p] = {**bounds(st, routing[p]), "floor_f1_all": every["floor_f1"], "ceiling_f1_all": every["ceiling_f1"],
                    "schema_calls": n_schema, "dense": st["dense"],
                    "fusion_weight": routing[p].get("fusion_weight", st["weight"]),
                    "train_pairs": routing[p].get("train_pairs", "own validation splits")}
        total += check[p]["llm_calls"] + check[p]["anchor_checks"] + n_schema
        c = check[p]
        prec = "-" if c["accepted_test_precision"] is None else f"{c['accepted_test_precision']:.3f}"
        log(f"[route] {p}: accepted {c['accepted']} (test precision {prec} of {c['accepted_test_judged']}), "
            f"LLM {c['llm_calls']} + {c['anchor_checks']} anchor checks + {n_schema} schema; "
            f"F1 no LLM {c['floor_f1']:.3f}, perfect LLM {c['ceiling_f1']:.3f} (test split)")
    with routing_path(args).open("wb") as fh:
        pickle.dump(routing, fh, protocol=pickle.HIGHEST_PROTOCOL)
    check_path = routing_path(args).with_name(routing_path(args).name.replace("routing", "route_check")
                                              .replace(".pkl", ".json"))
    check_path.write_text(json.dumps({"train_on": args.train_on, "pairs": check, "total_calls": total,
                                      "estimated_hours": total * SEC_PER_CALL / 3600}, indent=1))
    log(f"[route] done in {time.perf_counter() - tick:.0f}s: {total} LLM calls in all, "
        f"about {total * SEC_PER_CALL / 3600:.1f} h at {SEC_PER_CALL} s per call")


# --------------------------------------------------------------------------- match


def shortlists(state: dict, routing: dict) -> dict[str, list[tuple[str, float]]]:
    """Each routed page's top 5, skipping targets that an accepted page already takes."""
    taken = set(routing["accepted"].values())
    return {s: [(t, v) for t, v in routing["ranked"][s] if t not in taken][:SHORTLIST] for s in routing["llm"]}


def _wiki_domains(state: dict) -> tuple[str, str]:
    source = min(state["val"] | state["test"])
    target = next(iter(state["anchors"].values()), None) or state["keys"][0][1]
    return domain_of(source), domain_of(target)


def wiki_descriptions(args, cfg: dict, domains: tuple[str, str], client, memo: dict) -> dict[str, dict]:
    """Name, description and topic of a pair's two wikis. ``generic``: written by the LLM
    from a random sample of each wiki's pages; ``names`` (or no LLM): the name read from the
    wiki's address, nothing else."""
    out = {}
    for wiki, domain in zip((cfg["source"], cfg["target"]), domains):
        plain = {"name": name_from_domain(domain), "description": "", "topic": "", "domain": domain}
        if args.prompt_text != "generic" or client is None:
            out[wiki] = plain
            continue
        if wiki not in memo:
            doc = load_sample(state_dir(args), wiki)
            raw = client.ask(PROFILE_SYSTEM, profile_prompt(doc), PROFILE_SCHEMA)
            memo[wiki] = {**parse_profile(raw, plain["name"]), "domain": doc["domain"]}
            log(f"[match] {wiki}: described as {memo[wiki]['name']!r} ({memo[wiki]['description']}); "
                f"topic {memo[wiki]['topic']!r}")
        out[wiki] = memo[wiki]
    return out


def prompt_config(cfg: dict, style: str, wikis: dict[str, dict] | None = None) -> dict:
    """Prompt fields for one pair. ``generic`` and ``names`` use the same text for every
    pair apart from the wikis' own names and descriptions; ``curated`` is the first run's
    hand-written per-dataset text, for comparison only."""
    base = {"examples": LOOKALIKES, "qual_example": QUALIFIER_EXAMPLE, "extra_rules": ""}
    s, t = cfg["source"], cfg["target"]
    if style == "curated":
        return {**base, **curated_text(cfg["pair"], s, t)}
    ps, pt = wikis[s], wikis[t]
    ns, nt = ps["name"], pt["name"]
    if ns.lower() == nt.lower():  # tell two same-named wikis apart by their addresses
        ns, nt = f"{ns} ({ps['domain']})", f"{nt} ({pt['domain']})"

    def desc(p, name):
        if p.get("description"):
            return f"{name} ({p['description']})"
        return f"the {name}" if name.lower().endswith("wiki") else f"the {name} wiki"

    topics = []
    for topic in (ps.get("topic"), pt.get("topic")):
        if topic and topic.lower() not in [x.lower() for x in topics]:
            topics.append(topic)
    return {**base, "franchise": " and ".join(topics) or None, "source_desc": desc(ps, ns), "source_short": ns,
            "target_desc": desc(pt, nt), "target_short": nt}


def build_questions(state: dict, extra: dict, routing: dict, pcfg: dict, limit: int = 0,
                    any_rank: bool = True, demos: list[dict] | None = None) -> dict:
    """Every LLM question of one pair as (system, prompt) jobs: routed pages and anchor checks
    (with solved examples: by default from the pair's own validation reference pages), then
    classes and properties."""
    desc, labels, schema = extra["desc"], extra["labels"], extra["schema"]
    anchors, gold, val = state["anchors"], state["gold"], state["val"]
    short = shortlists(state, routing)
    llm_q = routing["llm"][:limit] if limit else routing["llm"]
    flagged = sorted(state["flagged"])[:limit] if limit else sorted(state["flagged"])
    all_alts = {s: [anchors[s]] + [t for t in state["anchor_alts"][s] if t != anchors[s]][:8]
                for s in state["flagged"]}
    alts = {s: all_alts[s] for s in flagged}

    if demos is None:  # solved examples: validation reference pages routed to the LLM or to the anchor check
        items = []
        for s, cands in [(s, [t for t, _ in short[s]]) for s in routing["llm"]] + sorted(all_alts.items()):
            if s in val and s in gold and cands:
                items.append({"source": s, "candidates": cands,
                              "answer": next((i for i, t in enumerate(cands, 1) if t in gold[s]), 0)})
        demos = pick_demos(items, labels, any_rank=any_rank)

    inst_jobs = [(s, [t for t, _ in short[s]]) for s in llm_q if short[s]]
    anchor_jobs = [(s, alts[s]) for s in flagged]
    schema_jobs = []
    for kind in ("class", "property"):  # exact-label matches are kept without asking
        for s, c in sorted(schema[kind]["candidates"].items()):
            if c and s not in schema[kind]["exact"]:
                schema_jobs.append((kind, s, [t for t, _ in c]))
    if limit:
        schema_jobs = schema_jobs[:limit]
    system, schema_system = system_prompt(pcfg), schema_system_prompt(pcfg)
    return {"demos": demos, "alts": alts, "inst_jobs": inst_jobs, "anchor_jobs": anchor_jobs,
            "schema_jobs": schema_jobs,
            "page_prompts": [(system, instance_prompt(pcfg, demos, s, c, desc)) for s, c in inst_jobs + anchor_jobs],
            "schema_prompts": [(schema_system, schema_prompt(pcfg, k, s, c, schema[k]["desc"]))
                               for k, s, c in schema_jobs]}


def result_dir(args) -> Path:
    return Path(args.out) if args.train_on == "split" else Path(args.out) / args.train_on


def demo_kind(args) -> str:
    # auto: as chosen on validation questions (step 3): the pair's own examples in the split
    # setting, none in the held-out settings (other pairs' examples scored 1.7 points lower)
    kind = args.demos if args.demos != "auto" else ("own" if args.train_on == "split" else "none")
    if kind == "own" and args.train_on != "split":
        sys.exit(f"--demos own uses the pair's own labels; it cannot go with --train-on {args.train_on}")
    if kind == "other-pairs" and args.train_on == "split":
        sys.exit("--demos other-pairs needs a held-out setting (--train-on other-pairs or unrelated-pairs)")
    return kind


def pair_prompts(args, state: dict, routing: dict, client, memo: dict) -> tuple[dict, list[dict] | None]:
    """The pair's prompt fields and, unless they come from its own validation split, its solved
    examples (none, or the training pairs' examples with their own names and texts)."""
    cfg = state["cfg"]
    wikis = {} if args.prompt_text == "curated" else wiki_descriptions(args, cfg, _wiki_domains(state), client, memo)
    pcfg = prompt_config(cfg, args.prompt_text, wikis)
    kind = demo_kind(args)
    if kind == "own":
        return pcfg, None
    if kind == "none":
        return pcfg, []
    demos = []
    for d in routing["demo_pool"]["first_run" if args.prompt_text == "curated" else "any_rank"]:
        w = d["wikis"]
        ww = {} if args.prompt_text == "curated" else wiki_descriptions(args, w, d["domains"], client, memo)
        demos.append({**d, "cfg": prompt_config(w, args.prompt_text, ww)})
    return pcfg, demos


def anchor_tally(state: dict, alts: dict, answers_anchor: dict, population) -> tuple[int, int]:
    """Anchors the LLM's re-pointing would fix and break among reference sources in ``population``."""
    gold, anchors = state["gold"], state["anchors"]
    proposed = {s: alts[s][choice - 1] for s, (choice, _) in answers_anchor.items()
                if choice and alts[s][choice - 1] != anchors[s]}
    fixes = sum(1 for s, t in proposed.items() if s in population and s in gold and t in gold[s])
    breaks = sum(1 for s in proposed if s in population and s in gold and anchors[s] in gold[s])
    return fixes, breaks


def load_pair(sd: Path, pair: str) -> tuple[dict, dict]:
    with (sd / f"{pair}.pkl").open("rb") as fh:
        state = pickle.load(fh)
    with (sd / f"{pair}.desc.pkl").open("rb") as fh:
        extra = pickle.load(fh)
    return state, extra


def stage_match(args) -> None:
    sd = state_dir(args)
    with routing_path(args).open("rb") as fh:
        routing_all = pickle.load(fh)
    demo_kind(args)
    client = None
    if not args.no_llm:
        client = OllamaClient(args.llm_model, host=args.ollama_host, workers=args.workers,
                              cache_path=Path(args.cache_dir) / f"llm_kg_{args.llm_model.replace(':', '_')}.jsonl")
        client.check()
        log(f"[match] LLM {args.llm_model} at {args.ollama_host}, {args.workers} parallel requests, "
            f"{len(client._cache)} answers already cached")
    summary, memo = {}, {}
    # held-out settings: whether to re-point anchors is decided on the training pairs, from
    # every reference anchor of theirs that their own prompts' answers would fix or break
    tallies = {}
    if args.train_on != "split" and client:
        for q in discover_pairs():
            state, extra = load_pair(sd, q)
            pcfg, demos = pair_prompts(args, state, routing_all[q], client, memo)
            qq = build_questions(state, extra, routing_all[q], pcfg, any_rank=args.prompt_text != "curated",
                                 demos=demos)
            raw = client.ask_all(qq["page_prompts"][len(qq["inst_jobs"]):], label=f"{q} anchor checks", log=log)
            answers = {s: (parse_choice(r, len(c)), r) for (s, c), r in zip(qq["anchor_jobs"], raw)}
            tallies[q] = anchor_tally(state, qq["alts"], answers, state["val"] | state["test"])
            log(f"[match] {q}: anchor re-pointing would fix {tallies[q][0]} and break {tallies[q][1]} "
                "reference anchors")
            del state, extra
            gc.collect()
    for pair in args.pairs:
        state, extra = load_pair(sd, pair)
        pcfg, demos = pair_prompts(args, state, routing_all[pair], client, memo)
        gate = None
        if args.train_on != "split":
            train = routing_all[pair]["train_pairs"]
            fixes, breaks = sum(tallies.get(q, (0, 0))[0] for q in train), sum(tallies.get(q, (0, 0))[1] for q in train)
            gate = {"use": fixes > breaks, "fixes": fixes, "breaks": breaks, "from": train}
        summary[pair] = match_pair(args, pair, state, extra, routing_all[pair], client, pcfg, demos, gate)
        del state, extra
        gc.collect()
    if memo:  # the LLM's own description of each wiki, for the record
        path = Path(args.out) / "wiki_profiles.json"
        old = json.loads(path.read_text()) if path.exists() else {}
        path.write_text(json.dumps({**old, **memo}, indent=1, sort_keys=True))
    write_summary(args, summary)


def match_pair(args, pair: str, state: dict, extra: dict, routing: dict, client, pcfg: dict,
               demos: list[dict] | None = None, gate: dict | None = None) -> dict:
    tick = time.perf_counter()
    cfg = state["cfg"]
    labels, schema = extra["labels"], extra["schema"]
    anchors, gold, val, test = state["anchors"], state["gold"], state["val"], state["test"]
    limit = args.limit_llm
    q = build_questions(state, extra, routing, pcfg, limit, any_rank=args.prompt_text != "curated", demos=demos)
    demos, alts = q["demos"], q["alts"]
    inst_jobs, anchor_jobs, schema_jobs = q["inst_jobs"], q["anchor_jobs"], q["schema_jobs"]
    n_calls = len(inst_jobs) + len(anchor_jobs) + len(schema_jobs)
    log(f"[match] {pair}: {len(inst_jobs)} page questions, {len(anchor_jobs)} anchor checks, "
        f"{len(schema_jobs)} class/property questions ({len(demos)} solved examples, "
        f"{args.prompt_text} prompt text, learning from {args.train_on})")

    answers_inst, answers_anchor, answers_schema = {}, {}, {}
    calls_before = client.calls if client else 0
    if client:
        raw = client.ask_all(q["page_prompts"], label=f"{pair} pages", log=log)
        for (s, c), r in zip(inst_jobs, raw[: len(inst_jobs)]):
            answers_inst[s] = (parse_choice(r, len(c)), r)
        for (s, c), r in zip(anchor_jobs, raw[len(inst_jobs):]):
            answers_anchor[s] = (parse_choice(r, len(c)), r)
        raw = client.ask_all(q["schema_prompts"], label=f"{pair} schema", log=log)
        for (k, s, c), r in zip(schema_jobs, raw):
            answers_schema[(k, s)] = (parse_choice(r, len(c)), r)
    llm_seconds = time.perf_counter() - tick

    # instances: anchors (after the check) > accepted > LLM picks; greedy 1:1 ---------------
    prob = {s: dict(routing["ranked"][s]) for s in routing["ranked"]}
    proposed = {s: alts[s][choice - 1] for s, (choice, _) in answers_anchor.items()
                if choice and alts[s][choice - 1] != anchors[s]}
    # re-point anchors only when that fixes more anchors than it breaks: on the pair's own
    # validation split, or (held-out settings) on the training pairs' references
    val_fixes, val_breaks = anchor_tally(state, alts, answers_anchor, val)
    use_check = (val_fixes > val_breaks) if gate is None else gate["use"]
    repointed = proposed if use_check else {}
    anchor_final = {**anchors, **repointed}
    claims = {s: (t, 3.0, "anchor-checked" if s in repointed else "anchor") for s, t in anchor_final.items()}
    claims.update({s: (t, 2.0 + routing["router"][s], "accept") for s, t in routing["accepted"].items()})
    llm_pick = {}
    for s, c in inst_jobs:
        choice = answers_inst.get(s, (None, ""))[0]
        if choice:
            llm_pick[s] = c[choice - 1]
            claims[s] = (c[choice - 1], prob[s].get(c[choice - 1], 0.0), "llm")
    no_llm_claims = {s: v for s, v in claims.items() if v[2] in ("anchor", "accept")}
    no_llm_claims.update({s: (anchors[s], 3.0, "anchor") for s in repointed})
    final = one_to_one({s: (t, c) for s, (t, c, _) in claims.items()})
    no_llm = one_to_one({s: (t, c) for s, (t, c, _) in no_llm_claims.items()})
    anchors_only = dict(anchors)
    how = {s: claims[s][2] for s in final}

    def scores(pred, pop):
        return kg_eval(pred, gold, state["gold_targets"], pop)

    inst = {name: {"test": scores(pred, test), "all": scores(pred, set(val) | set(test))}
            for name, pred in (("anchors_only", anchors_only), ("phase1_2", no_llm), ("phase1_2_3", final))}

    # classes and properties ---------------------------------------------------------
    schema_out, schema_pred = {}, {}
    for kind in ("class", "property"):
        sk = schema[kind]
        gt = {t for ts in sk["gold"].values() for t in ts}
        pop = set(sk["candidates"]) | set(sk["gold"])
        picks = {s: (t, 2.0) for s, (t, _) in sk["exact"].items()}
        for (k, s), (choice, _) in answers_schema.items():
            if k == kind and choice:
                t, v = sk["candidates"][s][choice - 1]
                picks[s] = (t, v)
        pred = one_to_one(picks)
        exact = {s: t for s, (t, _) in sk["exact"].items()}
        schema_out[kind] = {"sources": sk["n_source"], "targets": sk["n_target"], "questions": sum(
            1 for k, _, _ in schema_jobs if k == kind), "reference": sum(map(len, sk["gold"].values())),
            "exact_label": kg_eval(exact, sk["gold"], gt, pop), "llm": kg_eval(pred, sk["gold"], gt, pop)}
        schema_pred[kind] = pred if client else exact

    # LLM behaviour on the test split ---------------------------------------------------
    test_q = [s for s, _ in inst_jobs if s in test]
    llm_stats = {
        "page_questions": len(inst_jobs), "anchor_checks": len(anchor_jobs), "schema_questions": len(schema_jobs),
        "calls": n_calls, "new_calls": (client.calls - calls_before) if client else 0,
        "unparsed": sum(1 for v in list(answers_inst.values()) + list(answers_anchor.values())
                        + list(answers_schema.values()) if v[0] is None),
        "said_none": sum(1 for s in test_q if answers_inst.get(s, (None,))[0] == 0),
        "picked_top1": sum(1 for s in test_q if answers_inst.get(s, (None,))[0] == 1),
        "picked_other": sum(1 for s in test_q if (answers_inst.get(s, (None,))[0] or 0) > 1),
        "test_reference_questions": sum(1 for s in test_q if s in gold),
        "test_reference_right": sum(1 for s in test_q if s in gold and llm_pick.get(s) in gold[s]),
        "test_reference_answer_in_list": sum(1 for s, c in inst_jobs if s in test and s in gold
                                             and any(t in gold[s] for t in c)),
        "anchor_check_used": use_check, "anchor_check_val_fixes": val_fixes,
        "anchor_check_val_breaks": val_breaks, "anchor_check_decided_by": "own validation split" if gate is None
        else {k: gate[k] for k in ("fixes", "breaks", "from")}, "anchors_proposed": len(proposed),
        "anchors_repointed": len(repointed),
        "anchor_fixes_test": sum(1 for s, t in proposed.items() if s in test and s in gold and t in gold[s]),
        "anchor_breaks_test": sum(1 for s in proposed if s in test and s in gold and anchors[s] in gold[s]),
        "seconds": llm_seconds,
    }
    acc_j = [judged(state, s, t) for s, t in final.items() if how[s] == "accept" and s in test]
    acc_j = [x for x in acc_j if x is not None]

    # OAEI-style score of the whole alignment (all reference sources, KG-track rule) ---------
    combined_pred = {**{("instance", s): t for s, t in final.items()},
                     **{(k, s): t for k in schema_pred for s, t in schema_pred[k].items()}}
    combined_gold = {**{("instance", s): ts for s, ts in gold.items()},
                     **{(k, s): ts for k in schema for s, ts in schema[k]["gold"].items()}}
    combined_gt = {t for ts in combined_gold.values() for t in ts}
    overall = kg_eval(combined_pred, combined_gold, combined_gt, set(combined_pred) | set(combined_gold))

    metrics = {
        "pair": pair, "query_wiki": cfg["source"], "target_wiki": cfg["target"], "llm_model": None if args.no_llm
        else args.llm_model, "limit_llm": limit, "prompt_text": args.prompt_text, "train_on": args.train_on,
        "train_pairs": routing.get("train_pairs", "own validation splits"), "demos_from": demo_kind(args),
        "wiki_text": {k: pcfg.get(k) for k in ("franchise", "source_desc", "target_desc", "examples",
                                                "qual_example", "extra_rules")},
        "routing": {"queries": state["n_queries"], "anchors": len(anchors), "flagged_anchors": len(state["flagged"]),
                    "accepted": len(routing["accepted"]), "llm": len(routing["llm"]), "rejected": routing["rejected"],
                    "accept_threshold": routing["accept_threshold"], "reject_threshold": routing["reject_threshold"],
                    "budget": routing["budget"], "accept_precision_target": routing["accept_precision"],
                    "accepted_test_precision": (sum(acc_j) / len(acc_j)) if acc_j else None,
                    "accepted_test_judged": len(acc_j), "dense": state["dense"],
                    "fusion_weight": routing.get("fusion_weight", state["weight"])},
        "instances": inst, "schema": schema_out, "overall_all_sources": overall, "llm": llm_stats,
        "demos": [d["source"] for d in q["demos"]], "seconds_prepare": state["seconds"],
        "seconds_match": time.perf_counter() - tick,
    }
    write_pair_outputs(args, pair, cfg, state, routing, labels, final, how, schema_pred, schema, metrics,
                       inst_jobs, answers_inst, anchor_jobs, answers_anchor, schema_jobs, answers_schema)
    f = inst["phase1_2_3"]["test"]
    log(f"[match] {pair}: instances test P {f['precision']:.3f} R {f['recall']:.3f} F1 {f['f1']:.3f} "
        f"(no LLM {inst['phase1_2']['test']['f1']:.3f}); overall F1 {overall['f1']:.3f}; "
        f"{llm_stats['new_calls']} new LLM calls in {llm_seconds / 60:.1f} min")
    return metrics


def write_pair_outputs(args, pair, cfg, state, routing, labels, final, how, schema_pred, schema, metrics,
                       inst_jobs, answers_inst, anchor_jobs, answers_anchor, schema_jobs, answers_schema) -> None:
    out = result_dir(args) / pair
    out.mkdir(parents=True, exist_ok=True)
    gold, val = state["gold"], state["val"]
    triples = [(s, t, 1.0) for s, t in final.items()]
    triples += [(s, t, 1.0) for k in schema_pred for s, t in schema_pred[k].items()]
    if cfg["reversed"]:  # the reference lists the other wiki first
        triples = [(t, s, c) for s, t, c in triples]
    write_alignment(sorted(triples), out / "alignment.rdf")

    route_of = {s: "anchor" for s in state["anchors"]}
    route_of.update({s: "accept" for s in routing["accepted"]})
    route_of.update({s: "llm" for s in routing["llm"]})
    with (out / "predictions.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "source_label", "split", "route", "router", "predicted", "predicted_label",
                    "decided_by", "correct", "gold", "gold_label"])
        for s in sorted(state["val"] | state["test"]):
            t = final.get(s, "")
            g = sorted(gold.get(s, ()))
            correct = (t in gold[s]) if s in gold else (False if t and t in state["gold_targets"] else "")
            w.writerow([s, labels[s], "val" if s in val else "test", route_of.get(s, "reject"),
                        f"{routing['router'][s]:.4f}" if s in routing["router"] else "", t, labels.get(t, ""),
                        how.get(s, ""), correct, "|".join(g), "|".join(labels.get(x, "") for x in g)])
    with (out / "llm_decisions.jsonl").open("w") as fh:
        for kind, jobs, answers in (("page", inst_jobs, answers_inst), ("anchor-check", anchor_jobs, answers_anchor)):
            for s, c in jobs:
                choice, raw = answers.get(s, (None, ""))
                fh.write(json.dumps({"kind": kind, "source": s, "source_label": labels.get(s, ""),
                                     "candidates": [[t, labels.get(t, "")] for t in c], "choice": choice,
                                     "raw": raw, "gold": sorted(gold.get(s, ())),
                                     "split": "val" if s in val else "test"}) + "\n")
        for k, s, c in schema_jobs:
            choice, raw = answers_schema.get((k, s), (None, ""))
            fh.write(json.dumps({"kind": k, "source": s, "source_label": schema[k]["labels"].get(s, ""),
                                 "candidates": [[t, schema[k]["labels"].get(t, "")] for t in c], "choice": choice,
                                 "raw": raw, "gold": sorted(schema[k]["gold"].get(s, ()))}) + "\n")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1, default=float))
    (out / "report.md").write_text(render_pair_report(metrics))


def _pct(x) -> str:
    return "-" if x is None else f"{100 * x:.1f}"


def render_pair_report(m: dict) -> str:
    r, i, l = m["routing"], m["instances"], m["llm"]
    lines = [f"# KG track: {m['pair']} ({m['query_wiki']} → {m['target_wiki']})", "",
             f"LLM `{m['llm_model'] or 'disabled'}`" + (f", limited to {m['limit_llm']} questions per kind"
                                                       if m["limit_llm"] else "") + ".", "",
             "## Wiki pages, test split (held out from every tuning step)", "",
             "| Matcher | Precision | Recall | F1 | TP | FP | Reference |", "|---|---:|---:|---:|---:|---:|---:|"]
    for key, name in (("anchors_only", "Anchors only"), ("phase1_2", "Phase 1 + 2 (anchors + auto-accepts)"),
                      ("phase1_2_3", "**Phase 1 + 2 + 3**")):
        x = i[key]["test"]
        lines.append(f"| {name} | {_pct(x['precision'])} | {_pct(x['recall'])} | {_pct(x['f1'])} | {x['tp']} | "
                     f"{x['fp']} | {x['reference']} |")
    lines += ["", "A predicted pair is judged only when its source or its target is in the (partial) reference.",
              "", "## Routing of the query pages", "",
              f"- {r['queries']} query pages: {r['anchors']} anchors ({r['flagged_anchors']} checked by the LLM), "
              f"{r['accepted']} auto-accepted, {r['llm']} sent to the LLM, {r['rejected']} rejected.",
              f"- Accept: pooled router ≥ {r['accept_threshold'] if r['accept_threshold'] is None else round(r['accept_threshold'], 4)} "
              f"({_pct(r['accept_precision_target'])}% pooled validation precision); test precision of the "
              f"auto-accepts {_pct(r['accepted_test_precision'])}% over {r['accepted_test_judged']} judged.",
              f"- Reject: top-5 probability mass < {r['reject_threshold']:.4f} (budget {_pct(r['budget'])}% of the "
              "recoverable validation reference pages).",
              f"- Dense scores {'on' if r['dense'] else 'off'}, fusion weight {r['fusion_weight']}.", "",
              "## LLM", "",
              f"{l['calls']} questions ({l['page_questions']} pages, {l['anchor_checks']} anchor checks, "
              f"{l['schema_questions']} classes and properties), {l['new_calls']} answered by the server in this "
              f"run, {l['unparsed']} unreadable answers, {l['seconds'] / 60:.1f} min.", "",
              f"On test pages: {l['test_reference_right']} of {l['test_reference_questions']} reference pages right "
              f"({l['test_reference_answer_in_list']} had the answer in the list); 'none' {l['said_none']} times, "
              f"top-1 {l['picked_top1']}, another candidate {l['picked_other']}.", "",
              f"Anchor checks: the LLM proposed re-pointing {l['anchors_proposed']} anchors; on validation that "
              f"fixed {l['anchor_check_val_fixes']} and broke {l['anchor_check_val_breaks']}, so the check was "
              f"{'**applied**' if l['anchor_check_used'] else '**not applied**'} ({l['anchors_repointed']} "
              f"re-pointed). On test the proposals would fix {l['anchor_fixes_test']} and break "
              f"{l['anchor_breaks_test']}.", "", "## Classes and properties (all, no split)", "",
              "Exact-label matches are kept without asking; the LLM decides the others.", "",
              "| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for kind, s in m["schema"].items():
        lines.append(f"| {kind} | {s['sources']} | {s['questions']} | {s['reference']} | "
                     f"{_pct(s['exact_label']['f1'])} | {_pct(s['llm']['precision'])} | {_pct(s['llm']['recall'])} | "
                     f"{_pct(s['llm']['f1'])} |")
    o = m["overall_all_sources"]
    lines += ["", f"Whole alignment over all reference entities (pages, classes, properties): P {_pct(o['precision'])}, "
              f"R {_pct(o['recall'])}, F1 {_pct(o['f1'])}.", "",
              f"Time: prepare {m['seconds_prepare'] / 60:.1f} min, match {m['seconds_match'] / 60:.1f} min.", ""]
    return "\n".join(lines)


def write_summary(args, summary: dict) -> None:
    out = result_dir(args)
    old = json.loads((out / "summary.json").read_text()) if (out / "summary.json").exists() else {}
    old.update(summary)
    (out / "summary.json").write_text(json.dumps(old, indent=1, default=float))
    lines = ["# KG track v4: kgmatch results", "",
             f"Learning from: {args.train_on}; prompt text: {args.prompt_text}; solved examples: {demo_kind(args)}. "
             "Reject budget and accept target per `metrics.json`. Instance scores are on each pair's test "
             "split.", "",
             "| Pair | Pages F1, no LLM | Pages P | Pages R | **Pages F1** | Classes F1 | Properties F1 | "
             "Overall F1 (all) | LLM questions | LLM min |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for p in sorted(old):
        m = old[p]
        t = m["instances"]["phase1_2_3"]["test"]
        lines.append(f"| {p} | {_pct(m['instances']['phase1_2']['test']['f1'])} | {_pct(t['precision'])} | "
                     f"{_pct(t['recall'])} | **{_pct(t['f1'])}** | {_pct(m['schema']['class']['llm']['f1'])} | "
                     f"{_pct(m['schema']['property']['llm']['f1'])} | {_pct(m['overall_all_sources']['f1'])} | "
                     f"{m['llm']['calls']} | {m['llm']['seconds'] / 60:.0f} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    log(f"[match] summary written to {out / 'summary.md'}")


# --------------------------------------------------------------------------- CLI


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="kgmatch.kgtrack", description=__doc__.split("\n\n")[0])
    p.add_argument("--stage", choices=("prepare", "route", "match", "all"), default="all")
    pairs = discover_pairs()
    p.add_argument("--pairs", nargs="+", choices=pairs, default=pairs,
                   help="pairs for prepare and match (route always uses all of them)")
    p.add_argument("--out", default=str(PROJECT / "results" / "kgtrack"))
    p.add_argument("--cache-dir", default=str(PROJECT / ".cache"))
    p.add_argument("--embedding-model", default=EMBEDDING_MODEL)
    p.add_argument("--no-dense", nargs="*", default=[], choices=pairs,
                   help="pairs prepared without dense scores")
    p.add_argument("--accept-precision", type=float, default=0.97,
                   help="precision the auto-accept region must reach: on the labelled pages (split), or "
                        "the mean router score of the accepted pages (held-out, label-free)")
    p.add_argument("--budget", type=float, default=0.02,
                   help="share of the recoverable reference pages (split) or of the expected matches "
                        "(held-out, label-free) that the reject cut may lose")
    p.add_argument("--held-out-thresholds", choices=("label-free", "training-pairs"), default="label-free",
                   help="held-out settings: set the accept and reject thresholds from the pair's own scores "
                        "(label-free, default) or take them from the training pairs")
    p.add_argument("--prompt-text", choices=PROMPT_TEXT, default="names",
                   help="how the prompts describe the two wikis: names = the names in the wikis' addresses "
                        "(default, chosen on validation); generic = the LLM's own description of a random "
                        "sample of each wiki; curated = the first run's hand-written per-dataset text "
                        "(comparison only)")
    p.add_argument("--train-on", choices=TRAIN_ON, default="split",
                   help="what the scorer, router, thresholds, solved examples and anchor-check decision learn "
                        "from: split = every pair's own validation split; other-pairs = only the other pairs' "
                        "references; unrelated-pairs = only pairs sharing no wiki with it (route and match)")
    p.add_argument("--demos", choices=("auto", "own", "none", "other-pairs"), default="auto",
                   help="solved examples: own validation pages (split only), the training pairs' pages "
                        "(held-out only), or none; auto = own in the split setting, none in the held-out ones")
    p.add_argument("--llm-model", default=LLM_MODEL)
    p.add_argument("--ollama-host", default="http://localhost:11434")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--no-llm", action="store_true", help="match without Phase 3 (anchors + auto-accepts)")
    p.add_argument("--limit-llm", type=int, default=0, help="ask at most N questions per kind and pair (testing)")
    p.add_argument("--seed", type=int, default=13)
    p.add_argument("--force", action="store_true", help="rebuild a pair's state even if it exists")
    return p.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    tick = time.perf_counter()
    if args.stage in ("prepare", "all"):
        stage_prepare(args)
    if args.stage in ("route", "all"):
        stage_route(args)
    if args.stage in ("match", "all"):
        stage_match(args)
    log(f"finished stage {args.stage} in {(time.perf_counter() - tick) / 60:.1f} min")


if __name__ == "__main__":
    main()
