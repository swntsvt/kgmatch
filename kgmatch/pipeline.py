"""End-to-end three-phase KG matcher.

    Phase 1  character n-gram candidates (top-k1 per source)       -> kgcandgen
    Phase 2  dense re-ranking, fused score, shortlist (top-k2)     -> kgsemembed
    Phase 3  LLM picks among the shortlist when Phase 2 is unsure  -> local Ollama,
             and settles targets that several sources claim (1:1 tiebreak)

Every free setting (fusion weight, accept / reject thresholds, the margin that
counts as "too close to call") is tuned on a seeded validation split of the
source classes using Phase 1-2 scores only. The LLM never sees gold data, and
the headline numbers are reported on the held-out test split.

Run ``python -m kgmatch --help`` for options.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from kgmatch import evaluation as ev
from kgmatch.anchors import STRING_RULES, TIERS, anchor_candidates, combine
from kgmatch.kg_llm import PROFILE_SCHEMA, OllamaClient, parse_profile
from kgmatch.onto_text import PROFILE_SYSTEM, PROMPT_TEXT, name_from_iris, profile_prompt, prompt_text
from kgmatch.ontology import load_ontology, load_reference, write_alignment
from kgmatch.phase1_candidates import Candidates, generate_candidates
from kgmatch.phase2_embeddings import DEFAULT_MODEL as EMBEDDING_MODEL
from kgmatch.phase2_embeddings import Encoder, Ranked, Scored, fuse, score_candidates
from kgmatch.phase3_llm import DEFAULT_MODEL as LLM_MODEL
from kgmatch.phase3_llm import IGNORE_RULES, Decision, OllamaJudge, Tiebreak

PROJECT = Path(__file__).resolve().parents[1]
ANATOMY = PROJECT.parent / "kgsemembed" / "data" / "d2_anatomy"
# Same layout as kgcandgen's data_root: <root>/oaei.webdatacommons.org/<track>/...
DATA_ROOT = Path(os.environ.get("KGMATCH_DATA_ROOT", Path.home() / "oaei_track_cache"))
BIOML = DATA_ROOT / "oaei.webdatacommons.org" / "bio-ml-equiv-supervised" / "2022"
# Data paths and the validation-chosen encoder. The hand-written prompt text of the first
# runs lives in onto_text.CURATED (--prompt-text curated).
PRESETS = {
    "anatomy": {
        "source": ANATOMY / "source.rdf",
        "target": ANATOMY / "target.rdf",
        "reference": ANATOMY / "reference.rdf",
        # Chosen on validation Hits@1 after Phase 2 (step 2): BioLORD 0.950, bge-large 0.927.
        # The first runs used bge-large.
        "embedding_model": "FremyCompany/BioLORD-2023",
    },
    # Bio-ML 2022, semi-supervised setting: reference.rdf is the 70% test split and
    # input.rdf the 30% training split, used here only as the validation split.
    "ncit-doid": {
        "source": BIOML / "ncit-doid" / "source.rdf",
        "target": BIOML / "ncit-doid" / "target.rdf",
        "reference": BIOML / "ncit-doid" / "reference.rdf",
        "validation_reference": BIOML / "ncit-doid" / "input.rdf",
        # Chosen on validation Hits@1 after Phase 2: BioLORD 0.944, bge-large 0.938.
        "embedding_model": "FremyCompany/BioLORD-2023",
    },
    "neoplas": {
        "source": BIOML / "snomed.neoplas-ncit.neoplas" / "source.rdf",
        "target": BIOML / "snomed.neoplas-ncit.neoplas" / "target.rdf",
        "reference": BIOML / "snomed.neoplas-ncit.neoplas" / "reference.rdf",
        "validation_reference": BIOML / "snomed.neoplas-ncit.neoplas" / "input.rdf",
        # Chosen on validation Hits@1 after Phase 2: BioLORD 0.950, bge-large 0.918.
        "embedding_model": "FremyCompany/BioLORD-2023",
    },
}
# The other three Bio-ML equivalence tasks (added 2026-12-03, results/ontology_paper/bioml_more_plan.md):
# the same keys, with the encoder fixed to BioLORD-2023 as for every preset, not chosen on these tasks.
for _task, _folder in (("omim-ordo", "omim-ordo"), ("pharm", "snomed.pharm-ncit.pharm"),
                       ("body", "snomed.body-fma.body")):
    PRESETS[_task] = {
        "source": BIOML / _folder / "source.rdf",
        "target": BIOML / _folder / "target.rdf",
        "reference": BIOML / _folder / "reference.rdf",
        "validation_reference": BIOML / _folder / "input.rdf",
        "embedding_model": "FremyCompany/BioLORD-2023",
    }
# Bio-ML 2024 (Zenodo record 13119437, converted by scripts/bioml_zenodo_to_melt.py): the same
# equivalence mappings and train/test split as 2022 on larger ontologies, so each task keeps
# its 2022 preset's settings with the 2024 files (nothing was chosen on 2024 data).
BIOML_2024 = BIOML.parent / "2024"
for _task in ("ncit-doid", "neoplas", "omim-ordo", "pharm", "body"):
    PRESETS[f"{_task}-2024"] = {k: BIOML_2024 / Path(v).relative_to(BIOML) if k != "embedding_model" else v
                                for k, v in PRESETS[_task].items()}

Prediction = dict[str, tuple[str, float, str]]  # source -> (target, confidence, decided_by)


@dataclass
class Thresholds:
    anchors: dict        # per anchor tier: enabled, validation matches and precision
    weight: float        # fused = weight * lexical + (1 - weight) * dense
    accept: float        # auto-accept when top fused >= accept ...
    margin: float        # ... and top1 - top2 >= margin
    reject: float        # auto-reject when top fused < reject; otherwise ask the LLM
    phase1_only: float   # F1-optimal threshold of a Phase 1-only matcher (baseline)
    phase2_only: float   # F1-optimal threshold of a Phase 1+2 matcher (baseline)
    one_to_one: bool = True       # enforce 1:1: chosen by the validation F1 below
    val_f1_one_to_one: float = 0.0  # validation F1 of the no-LLM matcher with the 1:1 filter ...
    val_f1_many: float = 0.0        # ... and without it (several sources may share a target)


# --------------------------------------------------------------------------- helpers


def split_sources(uris, val_fraction: float, seed: int) -> tuple[set[str], set[str]]:
    order = sorted(uris)
    random.Random(seed).shuffle(order)
    n_val = round(len(order) * val_fraction)
    return set(order[:n_val]), set(order[n_val:])


def split_by_reference(uris, test_gold: ev.Gold, val_gold: ev.Gold,
                       seed: int) -> tuple[set[str], set[str]]:
    """Validation = the sources of a separate (training) reference, plus the same
    share of the unmatched sources, so both splits contain non-matching classes.
    A source in both references stays in the test split."""
    val = set(val_gold) - set(test_gold)
    others = sorted(set(uris) - set(test_gold) - set(val_gold))
    random.Random(seed).shuffle(others)
    share = len(val) / max(len(val) + len(test_gold), 1)
    val |= set(others[: round(len(others) * share)])
    return val, set(uris) - val


def gate_anchors(tier_matches: dict[str, dict[str, str]], gold: ev.Gold, val: set[str],
                 min_precision: float, min_support: int = 10) -> dict[str, dict]:
    """Switch each anchor tier on when it is precise enough on the validation split.

    Tiers are judged in order, each on the validation sources the enabled
    earlier tiers left over, which is how they are applied.
    """
    stats, taken = {}, set()
    for tier in TIERS:
        matches = {s: t for s, t in tier_matches[tier].items() if s in val and s not in taken}
        correct = sum(t in gold.get(s, ()) for s, t in matches.items())
        precision = correct / len(matches) if matches else 0.0
        enabled = len(matches) >= min_support and precision >= min_precision
        stats[tier] = {"enabled": enabled, "val_matches": len(matches), "val_precision": precision}
        if enabled:
            taken |= matches.keys()
    return stats


def margin_of(cands: list[Scored]) -> float:
    return cands[0].fused - (cands[1].fused if len(cands) > 1 else 0.0)


def _by_confidence(pred: Prediction) -> list[tuple[str, tuple[str, float, str]]]:
    return sorted(pred.items(), key=lambda kv: (-kv[1][1], kv[0]))


def one_to_one(pred: Prediction) -> Prediction:
    """Greedy 1:1 filter: each target keeps only its most confident source."""
    used, out = set(), {}
    for s, (t, score, how) in _by_confidence(pred):
        if t not in used:
            used.add(t)
            out[s] = (t, score, how)
    return out


def contested(pred: Prediction) -> dict[str, list[str]]:
    """Targets that more than one source claims -> claimants, most confident first."""
    claimants: dict[str, list[str]] = {}
    for s, (t, _, _) in _by_confidence(pred):
        claimants.setdefault(t, []).append(s)
    return {t: ss for t, ss in claimants.items() if len(ss) > 1}


def apply_tiebreaks(pred: Prediction, tiebreaks: dict[str, Tiebreak]) -> Prediction:
    """Each settled target keeps only the LLM's winner, or no source when it chose none."""
    out = dict(pred)
    for tb in tiebreaks.values():
        for s in tb.claimants:
            if s != tb.winner:
                out.pop(s, None)
        if tb.winner:
            t, score, how = out[tb.winner]
            out[tb.winner] = (t, score, f"{how}+tiebreak")
    return out


def _best_f1_threshold(top1: list[tuple[float, bool]], n_gold_pairs: int,
                       base_tp: int = 0, base_pred: int = 0) -> float:
    """Top-1 score threshold that maximises F1 when every source keeps its top-1.

    ``base_tp`` / ``base_pred`` count matches already fixed by another rule
    (the exact label anchors), so the threshold optimises the overall F1.
    """
    ordered = sorted(top1, key=lambda x: -x[0])
    best_f1, best_t, tp = -1.0, 1.0, base_tp
    for i, (score, correct) in enumerate(ordered, 1):
        tp += correct
        if i < len(ordered) and ordered[i][0] == score:
            continue  # only cut between distinct scores
        p, r = tp / (base_pred + i), tp / max(n_gold_pairs, 1)
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        if f1 > best_f1:
            best_f1, best_t = f1, score
    return best_t


def tune(scored: Ranked, phase1: Candidates, tier_matches: dict[str, dict[str, str]],
         gold: ev.Gold, val: set[str], k2: int, target_precision: float, anchor_precision: float,
         reject_quantile: float, min_accept: int = 20) -> Thresholds:
    """Pick every free setting on the validation split, from Phase 1-2 scores only."""
    val_gold = sorted(s for s in val if s in gold)
    n_gold_pairs = sum(len(gold[s]) for s in val_gold)

    anchor_stats = gate_anchors(tier_matches, gold, val, anchor_precision)
    val_anchors = {s: t for s, (t, _) in
                   combine(tier_matches, [k for k, v in anchor_stats.items() if v["enabled"]]).items()
                   if s in val}

    def hits(w: float) -> float:
        ranked = fuse({s: scored[s] for s in val_gold}, w)
        return ev.accuracy({s: c[0].target for s, c in ranked.items() if c}, gold, val_gold)

    weights = [round(float(w), 2) for w in np.arange(0, 1.0001, 0.05)]
    weight = max(weights, key=lambda w: (hits(w), -abs(w - 0.5)))

    anchored = set(val_anchors)
    base = dict(base_tp=sum(t in gold.get(s, ()) for s, t in val_anchors.items()),
                base_pred=len(anchored))
    phase1_only = _best_f1_threshold(
        [(c[0][1], c[0][0] in gold.get(s, ())) for s, c in phase1.items()
         if s in val and s not in anchored and c], n_gold_pairs, **base)
    shortlist = fuse({s: scored[s] for s in val}, weight, keep=k2)
    phase2_only = _best_f1_threshold(
        [(c[0].fused, c[0].target in gold.get(s, ())) for s, c in shortlist.items()
         if s not in anchored and c], n_gold_pairs, **base)

    # Auto-accept region for what the exact rule leaves: largest validation
    # coverage at >= target precision.
    rows = [(c[0].fused, margin_of(c), c[0].target in gold.get(s, ()))
            for s, c in shortlist.items() if c and s not in anchored]
    best = (0, 1.01, 1.0)
    for margin in [round(m, 2) for m in np.arange(0, 0.3001, 0.01)]:
        eligible = sorted((r for r in rows if r[1] >= margin), key=lambda r: -r[0])
        tp, cut = 0, None
        for i, (score, _, ok) in enumerate(eligible, 1):
            tp += ok
            boundary = i == len(eligible) or eligible[i][0] < score
            if boundary and i >= min_accept and tp / i >= target_precision:
                cut = (i, score)
        if cut and cut[0] > best[0]:
            best = (cut[0], cut[1], margin)
    _, accept, margin = best

    # Auto-reject only below what nearly every recoverable reference source scores.
    recoverable = [c[0].fused for s, c in shortlist.items()
                   if s in gold and c and any(x.target in gold[s] for x in c)]
    reject = float(np.quantile(recoverable, reject_quantile)) if recoverable else 0.0

    # Is the reference one-to-one? Score the no-LLM matcher (anchors + Phase 2
    # threshold, claims from every source) on the validation sources, with and
    # without the greedy 1:1 filter.
    claims = {s: (c[0].target, c[0].fused, "phase2") for s, c in fuse(scored, weight, keep=1).items()
              if c and c[0].fused >= phase2_only}
    claims.update({s: (t, 1.0, "anchor") for s, (t, _) in
                   combine(tier_matches, [k for k, v in anchor_stats.items() if v["enabled"]]).items()})

    def val_f1(pred: Prediction) -> float:
        return ev.precision_recall_f1({s: v[0] for s, v in pred.items()}, gold, sorted(val))["f1"]

    f1_one, f1_many = val_f1(one_to_one(claims)), val_f1(claims)
    return Thresholds(anchor_stats, weight, float(accept), float(margin),
                      min(reject, float(accept)), float(phase1_only), float(phase2_only),
                      f1_one >= f1_many, float(f1_one), float(f1_many))


def benchmark_scores(pred: Prediction, ref: set[tuple[str, str]],
                     null: set[tuple[str, str]] = frozenset()) -> dict:
    """Benchmark-style P/R/F1 over every predicted pair, as OAEI and Bio-ML score.

    Pairs in ``null`` (Bio-ML's training mappings in the semi-supervised setting)
    count as neither right nor wrong. ``reference_sources_only`` repeats the
    score on predictions whose source appears in the reference, the protocol of
    systems that only match the reference's source classes.
    """
    pairs = {(s, t) for s, (t, _, _) in pred.items()}
    ref_sources = {s for s, _ in ref}
    out = {}
    for name, cand in (("all_predictions", pairs),
                       ("reference_sources_only", {x for x in pairs if x[0] in ref_sources})):
        kept, gold = cand - null, ref - null
        tp = len(kept & gold)
        p, r = (tp / len(kept) if kept else 0.0), (tp / len(gold) if gold else 0.0)
        out[name] = {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0,
                     "tp": tp, "predicted": len(kept), "reference": len(gold)}
    return out


ROUTES = ("anchor", "accept", "llm", "reject")


def route(source: str, cands: list[Scored], anchors: dict, th: Thresholds) -> str:
    if source in anchors:
        return "anchor"
    if not cands or cands[0].fused < th.reject:
        return "reject"
    if cands[0].fused >= th.accept and margin_of(cands) >= th.margin:
        return "accept"
    return "llm"


# --------------------------------------------------------------------------- pipeline


def set_prompt_text(args: argparse.Namespace, sources, targets, cache_dir: Path, out_dir: Path) -> None:
    """Fill the prompt text from --prompt-text (onto_text); text given on the command line wins.

    The ``generic`` style asks the LLM to name each ontology from a sample of its classes; the
    answers are cached and written to <out>/ontology_profiles.json. Without the LLM there is
    no prompt, so ``generic`` records the placeholder text instead."""
    style, profiles = args.prompt_text, None
    if style == "generic" and args.no_llm:
        style = "placeholder"
    if style == "generic":
        client = OllamaClient(args.llm_model, host=args.ollama_host, workers=args.llm_workers,
                              cache_path=cache_dir / f"llm_onto_profiles_{args.llm_model.replace(':', '_')}.jsonl")
        client.check()
        profiles = {}
        for side, entities in (("source", sources), ("target", targets)):
            raw = client.ask(PROFILE_SYSTEM, profile_prompt(entities), PROFILE_SCHEMA)
            profiles[side] = parse_profile(raw, name_from_iris(entities))
        (out_dir / "ontology_profiles.json").write_text(json.dumps(profiles, indent=1))
    text = prompt_text(style, None if args.custom else args.preset, sources, targets, profiles)
    for key in ("source_name", "target_name", "domain", "qualifiers", "tiebreak_rules"):
        if getattr(args, key) is None:
            setattr(args, key, text[key])
    args.biomedical = text["biomedical"]


def pick_demos(val, gold, routes, shortlist, sources, targets, seed: int) -> list[tuple]:
    """Up to three solved examples from validation close calls whose source has a reference
    target: one where the answer is candidate 1, one where it is a lower candidate, and one
    where the reference target is not shortlisted (answer 0, none). Drawn with a seeded
    generator, in that order; a kind with no case is skipped."""
    groups: dict[str, list[tuple[str, int]]] = {"top": [], "lower": [], "none": []}
    for s in sorted(val):
        if routes.get(s) != "llm" or s not in gold:
            continue
        hit = next((i for i, c in enumerate(shortlist[s], 1) if c.target in gold[s]), 0)
        groups["top" if hit == 1 else "lower" if hit else "none"].append((s, hit))
    rng, out = random.Random(seed), []
    for kind in ("top", "lower", "none"):
        if groups[kind]:
            s, hit = rng.choice(groups[kind])
            out.append((sources[s], [targets[c.target] for c in shortlist[s]], hit))
    return out


def prepare(args: argparse.Namespace) -> dict:
    """Everything before the LLM: load, split, prompt text, Phases 1-2, tuning and routing."""
    out_dir, cache_dir = Path(args.out), Path(args.cache_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    timings: dict[str, float] = {}

    tick = time.perf_counter()
    # classes marked use_in_alignment=false (Bio-ML 2023+) are context only: neither sources nor
    # candidate targets, as the benchmark's evaluation ignores them
    unused = {"source": set(), "target": set()}
    sources = load_ontology(args.source, skipped=unused["source"])
    targets = load_ontology(args.target, skipped=unused["target"])

    def clean(raw: ev.Gold) -> ev.Gold:
        kept = {s: {t for t in ts if t in targets} for s, ts in raw.items() if s in sources}
        return {s: ts for s, ts in kept.items() if ts}

    gold = clean(load_reference(args.reference))
    if args.validation_reference:
        val_gold = clean(load_reference(args.validation_reference))
        val, test = split_by_reference(sources, gold, val_gold, args.seed)
        for s, ts in val_gold.items():
            gold.setdefault(s, set()).update(ts)
    else:
        val, test = split_sources(sources, args.val_fraction, args.seed)
    timings["load"] = time.perf_counter() - tick
    print(f"Loaded {len(sources)} source and {len(targets)} target classes, "
          f"{sum(map(len, gold.values()))} reference pairs; split {len(val)} val / {len(test)} test")
    if unused["source"] or unused["target"]:
        print(f"Left out {len(unused['source'])} source and {len(unused['target'])} target classes "
              "marked use_in_alignment=false (context only; the benchmark ignores them)")
    set_prompt_text(args, sources, targets, cache_dir, out_dir)
    print(f"Prompt text ({args.prompt_text}): {args.source_name} → {args.target_name}; "
          f"domain {args.domain!r}; qualifiers {args.qualifiers!r}; string rules {args.string_rules}")

    # Phase 1 --------------------------------------------------------------
    tick = time.perf_counter()
    phase1 = generate_candidates(sources, targets, top_k=args.k1)
    tier_matches = anchor_candidates(sources, targets, rules=args.string_rules)
    timings["phase1"] = time.perf_counter() - tick

    # Phase 2 --------------------------------------------------------------
    tick = time.perf_counter()
    encoder = Encoder(args.embedding_model, cache_dir=cache_dir / "embeddings")
    scored = score_candidates(phase1, sources, targets, encoder)
    th = tune(scored, phase1, tier_matches, gold, val, args.k2, args.target_precision,
              args.anchor_precision, args.reject_quantile)
    anchors = combine(tier_matches, [k for k, v in th.anchors.items() if v["enabled"]])
    ranked = fuse(scored, th.weight)
    shortlist = {s: c[: args.k2] for s, c in ranked.items()}
    routes = {s: route(s, shortlist[s], anchors, th) for s in sources}
    timings["phase2"] = time.perf_counter() - tick
    print("Anchor tiers on validation:",
          {k: f"{'on' if v['enabled'] else 'off'} ({v['val_matches']} @ {v['val_precision']:.3f})"
           for k, v in th.anchors.items()})
    print("Tuned on validation:", {k: round(v, 4) for k, v in asdict(th).items() if k != "anchors"})
    print("Routing:", {r: sum(v == r for v in routes.values()) for r in ROUTES})
    return dict(out_dir=out_dir, cache_dir=cache_dir, timings=timings, sources=sources, targets=targets, unused=unused,
                gold=gold, val=val, test=test, phase1=phase1, tier_matches=tier_matches, th=th,
                anchors=anchors, ranked=ranked, shortlist=shortlist, routes=routes)


def run(args: argparse.Namespace) -> dict:
    st = prepare(args)
    out_dir, cache_dir, timings = st["out_dir"], st["cache_dir"], st["timings"]
    sources, targets, gold, val, test = st["sources"], st["targets"], st["gold"], st["val"], st["test"]
    phase1, th, anchors, ranked = st["phase1"], st["th"], st["anchors"], st["ranked"]
    shortlist, routes = st["shortlist"], st["routes"]

    # Phase 3 --------------------------------------------------------------
    tick = time.perf_counter()
    decisions: dict[str, Decision] = {}
    judge = None
    demos = pick_demos(val, gold, routes, shortlist, sources, targets, args.seed) if args.demos == "own" else []
    if not args.no_llm:
        judge = OllamaJudge(args.llm_model, host=args.ollama_host, workers=args.llm_workers,
                            cache_path=cache_dir / f"llm_{args.llm_model.replace(':', '_')}.jsonl",
                            source_name=args.source_name, target_name=args.target_name,
                            domain=args.domain, qualifiers=args.qualifiers,
                            extra_rules=args.llm_rules, tiebreak_rules=args.tiebreak_rules,
                            biomedical=args.biomedical, ignore=args.ignore_rule, demos=demos)
        judge.check()
        jobs = [(sources[s], shortlist[s]) for s in sorted(sources) if routes[s] == "llm"]
        decisions = judge.decide_all(jobs, targets)
    timings["phase3"] = time.perf_counter() - tick

    # Assemble the three matchers -----------------------------------------
    final: Prediction = {}
    for s, cands in shortlist.items():
        if routes[s] == "anchor":
            final[s] = (anchors[s][0], 1.0, f"phase1-{anchors[s][1].replace(' ', '-')}")
        elif routes[s] == "accept":
            final[s] = (cands[0].target, cands[0].fused, "phase2-accept")
        elif routes[s] == "llm" and args.no_llm and cands[0].fused >= th.phase2_only:
            final[s] = (cands[0].target, cands[0].fused, "phase2-threshold")
        elif routes[s] == "llm" and s in decisions and decisions[s].target:
            chosen = next(c for c in cands if c.target == decisions[s].target)
            final[s] = (chosen.target, chosen.fused, "phase3-llm")

    # 1:1 conflicts: an anchor keeps its target; otherwise the LLM picks among
    # the claimants. Without the LLM (or with --no-tiebreak) the greedy filter
    # keeps the most confident claimant. When validation shows that the
    # reference is not one-to-one, every claim is kept.
    tick = time.perf_counter()
    conflicts = contested(final) if th.one_to_one else {}
    tiebreaks: dict[str, Tiebreak] = {}
    finish = one_to_one if th.one_to_one else dict
    if judge and not args.no_tiebreak:
        jobs = [(targets[t], [sources[s] for s in ss]) for t, ss in sorted(conflicts.items())
                if not any(routes[s] == "anchor" for s in ss)]
        tiebreaks = judge.tiebreak_all(jobs)
    timings["tiebreak"] = time.perf_counter() - tick
    greedy = finish(final)
    claims = final
    final = finish(apply_tiebreaks(final, tiebreaks))
    if th.one_to_one:
        print(f"1:1 conflicts: {len(conflicts)} contested targets, {len(tiebreaks)} settled by the LLM, "
              f"{sum(tb.winner is None for tb in tiebreaks.values())} of them with no winner")
    else:
        print(f"1:1 filter off (validation F1 {th.val_f1_many:.3f} without it, "
              f"{th.val_f1_one_to_one:.3f} with it): sources may share a target")
    # Baselines share the anchors, so Phase 3 is compared with the strongest
    # matcher that uses no LLM.
    fixed = {s: (t, 1.0, f"phase1-{tier.replace(' ', '-')}") for s, (t, tier) in anchors.items()}
    baseline1 = finish({**{s: (c[0][0], c[0][1], "phase1") for s, c in phase1.items()
                           if c and c[0][1] >= th.phase1_only}, **fixed})
    baseline2 = finish({**{s: (c[0].target, c[0].fused, "phase2") for s, c in shortlist.items()
                           if c and c[0].fused >= th.phase2_only}, **fixed})

    matchers = {"phase1_only": baseline1, "phase1_2": baseline2, "phase1_2_3": final}
    if tiebreaks:
        matchers["phase1_2_3_greedy"] = greedy
    metrics = evaluate(phase1, ranked, shortlist, routes, decisions, final, baseline2, matchers,
                       gold, test, set(sources), args, claims, conflicts, tiebreaks, greedy)
    def ref_pairs(path) -> set[tuple[str, str]]:
        return {(s, t) for s, ts in load_reference(path).items() for t in ts}

    null = ref_pairs(args.validation_reference) if args.validation_reference else set()
    metrics["benchmark"] = {
        "protocol": "Bio-ML semi-supervised (training mappings ignored)" if args.validation_reference
                    else "OAEI (whole reference)",
        **{key: benchmark_scores(pred, ref_pairs(args.reference), null) for key, pred in matchers.items()},
    }
    val_gold_sources = [s for s in val if s in gold]
    metrics["validation"] = {
        "sources": len(val), "reference_sources": len(val_gold_sources),
        "phase1_hits_at_1": ev.recall_at_k({s: [t for t, _ in c] for s, c in phase1.items()},
                                           gold, val_gold_sources, 1),
        "phase2_hits_at_1": ev.recall_at_k({s: [c.target for c in cs] for s, cs in ranked.items()},
                                           gold, val_gold_sources, 1),
    }
    metrics["demos"] = [d[0].uri for d in demos]
    if st["unused"]["source"] or st["unused"]["target"]:  # only Bio-ML 2023+ marks any: earlier outputs are unchanged
        metrics["unused_classes"] = {side: len(uris) for side, uris in st["unused"].items()}
    metrics.update(thresholds=asdict(th), timings_seconds={k: round(v, 1) for k, v in timings.items()},
                   config={k: str(v) for k, v in vars(args).items()})
    print(f"Validation Hits@1: Phase 1 {metrics['validation']['phase1_hits_at_1']:.3f}, "
          f"Phase 2 {metrics['validation']['phase2_hits_at_1']:.3f}")
    write_outputs(out_dir, sources, targets, gold, val, shortlist, routes, decisions, final, metrics,
                  claims, tiebreaks)
    return metrics


def evaluate(phase1, ranked, shortlist, routes, decisions, final, baseline2, matchers,
             gold, test, everything, args, claims=None, conflicts=None, tiebreaks=None,
             greedy=None) -> dict:
    p1 = {s: [t for t, _ in c] for s, c in phase1.items()}
    p2 = {s: [c.target for c in cands] for s, cands in ranked.items()}

    def right(s: str, pred: Prediction) -> bool:
        """A decision is right when it names a gold target, or abstains on a source with none."""
        target = pred[s][0] if s in pred else None
        return target in gold[s] if s in gold else target is None

    out = {}
    for name, pop in (("test", test), ("all", everything)):
        routed = [s for s in pop if routes[s] == "llm"]
        out[name] = {
            "ranking": {
                "phase1": {f"recall_at_{args.k1}": ev.recall_at_k(p1, gold, pop, args.k1),
                           "hits_at_1": ev.recall_at_k(p1, gold, pop, 1), "mrr": ev.mrr(p1, gold, pop)},
                "phase2": {f"recall_at_{args.k2}": ev.recall_at_k(p2, gold, pop, args.k2),
                           "hits_at_1": ev.recall_at_k(p2, gold, pop, 1), "mrr": ev.mrr(p2, gold, pop)},
            },
            "matching": {
                key: {**ev.precision_recall_f1({s: v[0] for s, v in pred.items()}, gold, pop),
                      "accuracy": ev.accuracy({s: v[0] for s, v in pred.items()}, gold, pop)}
                for key, pred in matchers.items()
            },
            "routing": {r: sum(routes[s] == r for s in pop) for r in ROUTES},
            "llm_cases": {
                "routed": len(routed),
                "routed_with_reference": sum(s in gold for s in routed),
                "phase1_2_right": sum(right(s, baseline2) for s in routed),
                "phase1_2_3_right": sum(right(s, final) for s in routed),
                "llm_kept_top1": sum(1 for s in pop if s in decisions and decisions[s].target
                                     == shortlist[s][0].target),
                "llm_changed_choice": sum(1 for s in pop if s in decisions and decisions[s].target
                                          not in (None, shortlist[s][0].target)),
                "llm_said_none": sum(1 for s in pop if s in decisions and decisions[s].target is None),
            },
            "tiebreak": _tiebreak_stats(pop, conflicts or {}, tiebreaks or {}, greedy or {}, final,
                                        routes, gold),
        }
    return out


def _tiebreak_stats(pop, conflicts, tiebreaks, greedy, final, routes, gold) -> dict:
    """Contested targets with a claimant in ``pop``, and the claimant pairs each filter keeps."""
    mine = {t: ss for t, ss in conflicts.items() if any(s in pop for s in ss)}
    judged = [t for t in mine if t in tiebreaks]

    def kept(pred):
        pairs = [(s, t) for t in judged for s in mine[t] if s in pop and pred.get(s, (None,))[0] == t]
        right = sum(t in gold.get(s, ()) for s, t in pairs)
        return {"right": right, "wrong": len(pairs) - right}

    return {
        "contested_targets": len(mine),
        "kept_by_anchor": sum(any(routes[s] == "anchor" for s in ss) for ss in mine.values()),
        "judged_by_llm": len(judged),
        "llm_kept_most_confident": sum(tiebreaks[t].winner == mine[t][0] for t in judged),
        "llm_picked_another": sum(tiebreaks[t].winner not in (None, mine[t][0]) for t in judged),
        "llm_said_none": sum(tiebreaks[t].winner is None for t in judged),
        "reference_claimants": sum(1 for t in judged for s in mine[t]
                                   if s in pop and t in gold.get(s, ())),
        "greedy": kept(greedy),
        "tiebreak": kept(final),
    }


# --------------------------------------------------------------------------- outputs


def write_outputs(out_dir, sources, targets, gold, val, shortlist, routes, decisions, final, metrics,
                  claims=None, tiebreaks=None):
    claims, tiebreaks = claims or {}, tiebreaks or {}
    contest = {s: ("won" if tb.winner == s else "lost") for tb in tiebreaks.values() for s in tb.claimants}
    write_alignment([(s, t, conf) for s, (t, conf, _) in sorted(final.items())], out_dir / "alignment.rdf")
    with (out_dir / "predictions.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["source", "source_label", "split", "route", "predicted", "predicted_label",
                    "decided_by", "confidence", "correct", "gold", "gold_label", "llm_reason",
                    "tiebreak"])
        for s in sorted(sources):
            t, conf, how = final.get(s, ("", "", ""))
            g = sorted(gold.get(s, ()))
            w.writerow([s, sources[s].label, "val" if s in val else "test", routes[s], t,
                        targets[t].label if t else "", how, f"{conf:.4f}" if t else "",
                        (t in gold[s]) if s in gold else (False if t else ""),
                        "|".join(g), "|".join(targets[x].label for x in g),
                        decisions[s].reason if s in decisions else "", contest.get(s, "")])
    with (out_dir / "llm_decisions.jsonl").open("w") as fh:
        for s, d in sorted(decisions.items()):
            fh.write(json.dumps({"source": s, "source_label": sources[s].label,
                                 "shortlist": [[c.target, targets[c.target].label, round(c.fused, 4)]
                                               for c in shortlist[s]],
                                 "choice": d.target, "reason": d.reason, "gold": sorted(gold.get(s, ()))})
                     + "\n")
    with (out_dir / "tiebreaks.jsonl").open("w") as fh:
        for t, tb in sorted(tiebreaks.items()):
            fh.write(json.dumps({"target": t, "target_label": targets[t].label,
                                 "claimants": [[s, sources[s].label, round(claims[s][1], 4), claims[s][2],
                                                t in gold.get(s, ())] for s in tb.claimants],
                                 "winner": tb.winner, "reason": tb.reason}) + "\n")
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    (out_dir / "report.md").write_text(render_report(metrics))


def render_report(m: dict) -> str:
    def pct(x):
        return f"{100 * x:.1f}"

    th, t = m["thresholds"], m["test"]
    k1, k2 = m["config"]["k1"], m["config"]["k2"]
    lines = [
        "# Three-phase KG matcher: results",
        "",
        f"Source `{Path(m['config']['source']).name}` → target `{Path(m['config']['target']).name}`; "
        f"embedding model `{m['config']['embedding_model']}`; LLM `{m['config']['llm_model']}`"
        + (" (disabled)" if m["config"]["no_llm"] == "True" else "") + ".",
        "",
        "## Test split (held out from every tuning step)",
        "",
        "| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |",
        "|---|---:|---:|---:|---:|---|",
    ]
    rows = [("phase1_only", "Phase 1 only (n-gram top-1)"), ("phase1_2", "Phase 1 + 2 (fused top-1)")]
    if "phase1_2_3_greedy" in t["matching"]:
        rows += [("phase1_2_3_greedy", "Phase 1 + 2 + 3, greedy 1:1 filter"),
                 ("phase1_2_3", "**Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts**")]
    else:
        rows += [("phase1_2_3", "**Phase 1 + 2 + 3 (LLM on close calls)**")]
    for key, name in rows:
        r = t["matching"][key]
        lines.append(f"| {name} | {pct(r['precision'])} | {pct(r['recall'])} | {pct(r['f1'])} | "
                     f"{pct(r['accuracy'])} | {r['tp']} / {r['predicted']} / {r['reference']} |")
    rk = t["ranking"]
    lines += [
        "",
        "Accuracy: share of reference source classes whose single predicted target is correct. "
        "Every matcher shares the Phase 1 anchors. "
        + ("When several sources claim one target, the baselines keep the most confident (greedy "
           "1:1 filter); the full matcher asks the LLM unless an anchor claims it."
           if th.get("one_to_one", True) else
           "The 1:1 filter is off for this dataset (validation showed that its reference maps "
           "several sources to one target), so every matcher keeps all claims."),
        "",
        "Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):",
        "",
        "| Stage | Hits@1 | MRR | Gold kept in list |",
        "|---|---:|---:|---:|",
        f"| Phase 1: n-gram order | {pct(rk['phase1']['hits_at_1'])} | {rk['phase1']['mrr']:.3f} | "
        f"{pct(rk['phase1'][f'recall_at_{k1}'])} (top {k1}) |",
        f"| Phase 2: fused re-rank | {pct(rk['phase2']['hits_at_1'])} | {rk['phase2']['mrr']:.3f} | "
        f"{pct(rk['phase2'][f'recall_at_{k2}'])} (top {k2}) |",
        "",
        "## Where Phase 3 was used (test split)",
        "",
        f"Routing: {t['routing']['anchor']} accepted as Phase 1 anchors, "
        f"{t['routing']['accept']} auto-accepted on a clear Phase 2 lead, "
        f"{t['routing']['llm']} sent to the LLM as close calls, "
        f"{t['routing']['reject']} auto-rejected.",
        "",
    ]
    if m["config"]["no_llm"] == "True":
        lines.append("Phase 3 was disabled: close calls kept the Phase 2 top-1 when it cleared the "
                     "Phase 1+2 threshold.")
    else:
        c = t["llm_cases"]
        lines.append(
        f"Of the {c['routed']} close calls ({c['routed_with_reference']} with a reference match, "
        f"{c['routed'] - c['routed_with_reference']} without), the Phase 1 + 2 matcher decided "
        f"{c['phase1_2_right']} correctly ({pct(c['phase1_2_right'] / max(c['routed'], 1))}%) and the "
        f"LLM {c['phase1_2_3_right']} ({pct(c['phase1_2_3_right'] / max(c['routed'], 1))}%); a "
        "decision is correct when it names a reference target, or abstains where there is none. "
        f"The LLM kept Phase 2's top-1 "
        f"{t['llm_cases']['llm_kept_top1']} times, picked another candidate "
        f"{t['llm_cases']['llm_changed_choice']} times and answered 'none' "
        f"{t['llm_cases']['llm_said_none']} times.")
        tb = t["tiebreak"]
        if tb["judged_by_llm"]:
            g, w = tb["greedy"], tb["tiebreak"]
            lines += [
                "",
                f"1:1 conflicts: {tb['contested_targets']} targets were claimed by more than one source; "
                f"{tb['kept_by_anchor']} went to the anchor that claimed them and {tb['judged_by_llm']} "
                f"were settled by the LLM, which kept the most confident claimant "
                f"{tb['llm_kept_most_confident']} times, picked another {tb['llm_picked_another']} times "
                f"and rejected every claimant {tb['llm_said_none']} times. Over the test claimants of "
                f"those targets ({tb['reference_claimants']} are reference matches) the greedy filter "
                f"keeps {g['right']} right and {g['wrong']} wrong pairs, the LLM tiebreak "
                f"{w['right']} right and {w['wrong']} wrong.",
            ]
    lines += [
        "",
        "## Settings tuned on the validation split",
        "",
        f"Validation split: {m['validation']['sources']} source classes, "
        f"{m['validation']['reference_sources']} with a reference match"
        + (f" (from `{Path(m['config']['validation_reference']).name}`)"
           if m["config"]["validation_reference"] != "None" else "")
        + f"; Hits@1 Phase 1 {pct(m['validation']['phase1_hits_at_1'])}, "
        f"Phase 2 {pct(m['validation']['phase2_hits_at_1'])}.",
        "",
        f"- anchor tiers (on when validation precision ≥ {float(m['config']['anchor_precision']):.2f}): "
        + "; ".join(f"{k} {'**on**' if v['enabled'] else 'off'} ({v['val_matches']} at "
                    f"{pct(v['val_precision'])}%)" for k, v in th["anchors"].items()),
        f"- fusion weight (lexical share): {th['weight']:.2f}",
        f"- auto-accept: fused ≥ {th['accept']:.4f} and margin ≥ {th['margin']:.2f}",
        f"- auto-reject: fused < {th['reject']:.4f}",
        f"- baseline thresholds: Phase 1 {th['phase1_only']:.4f}, Phase 1+2 {th['phase2_only']:.4f}",
        f"- 1:1 filter: {'**on**' if th.get('one_to_one', True) else '**off**'} (validation F1 of the "
        f"no-LLM matcher {th.get('val_f1_one_to_one', 0):.3f} with it, {th.get('val_f1_many', 0):.3f} without)",
        "",
        "## All source classes (validation + test)",
        "",
        "| Matcher | Precision | Recall | F1 | Accuracy |",
        "|---|---:|---:|---:|---:|",
    ]
    for key, name in (("phase1_only", "Phase 1 only"), ("phase1_2", "Phase 1 + 2"),
                      ("phase1_2_3_greedy", "Phase 1 + 2 + 3, greedy 1:1"),
                      ("phase1_2_3", "Phase 1 + 2 + 3")):
        if key not in m["all"]["matching"]:
            continue
        r = m["all"]["matching"][key]
        lines.append(f"| {name} | {pct(r['precision'])} | {pct(r['recall'])} | {pct(r['f1'])} | "
                     f"{pct(r['accuracy'])} |")
    if "benchmark" in m:
        b = m["benchmark"]
        lines += [
            "",
            f"## Benchmark scoring: {b['protocol']}",
            "",
            "Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the "
            "predictions whose source class appears in the reference, the protocol of systems that "
            "only match those classes.",
            "",
            "| Matcher | P | R | F1 | P, reference sources only | R | F1 |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for key, name in (("phase1_only", "Phase 1 only"), ("phase1_2", "Phase 1 + 2"),
                          ("phase1_2_3_greedy", "Phase 1 + 2 + 3, greedy 1:1"),
                          ("phase1_2_3", "Phase 1 + 2 + 3")):
            if key in b:
                a, o = b[key]["all_predictions"], b[key]["reference_sources_only"]
                lines.append(f"| {name} | {pct(a['precision'])} | {pct(a['recall'])} | {pct(a['f1'])} | "
                             f"{pct(o['precision'])} | {pct(o['recall'])} | {pct(o['f1'])} |")
    lines += ["", "Timings (s): " + ", ".join(f"{k} {v}" for k, v in m["timings_seconds"].items()), ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="kgmatch", description=__doc__.split("\n\n")[0])
    p.add_argument("--preset", default="anatomy", choices=sorted(PRESETS),
                   help="dataset preset supplying default paths and ontology names")
    p.add_argument("--source", help="source ontology (RDF/XML)")
    p.add_argument("--target", help="target ontology (RDF/XML)")
    p.add_argument("--reference", help="OAEI reference alignment (scored)")
    p.add_argument("--validation-reference",
                   help="separate reference used only for tuning (e.g. Bio-ML input.rdf); "
                        "without it a seeded --val-fraction of the source classes is held out")
    p.add_argument("--prompt-text", choices=PROMPT_TEXT, default="placeholder",
                   help="how the prompts name the ontologies, the domain and the qualifier examples "
                        "(kgmatch.onto_text); 'curated' is the first runs' hand-written text, for ablation")
    p.add_argument("--string-rules", choices=STRING_RULES, default="generic",
                   help="anchor string rules (kgmatch.anchors); 'curated' adds the first runs' vertebra "
                        "rewrite, UK-to-US spelling list and 'nos' stopword")
    p.add_argument("--ignore-rule", choices=sorted(IGNORE_RULES), default="neutral",
                   help="wording of the prompts' 'ignore differences of ...' line (phase3_llm.IGNORE_RULES)")
    p.add_argument("--demos", choices=("none", "own"), default="own",
                   help="solved examples in the close-call prompt: none, or three of the pair's own "
                        "validation close calls (pick_demos)")
    p.add_argument("--source-name", help="overrides --prompt-text")
    p.add_argument("--target-name", help="overrides --prompt-text")
    p.add_argument("--domain", help="subject named in the LLM's system prompt (overrides --prompt-text)")
    p.add_argument("--qualifiers", help="examples of qualifiers that make a candidate broader or narrower "
                                        "(overrides --prompt-text)")
    p.add_argument("--llm-rule", action="append", dest="llm_rules",
                   help="extra rule line for the LLM prompt (repeatable)")
    p.add_argument("--tiebreak-rule", action="append", dest="tiebreak_rules",
                   help="extra rule line for the 1:1 tiebreak prompt only (repeatable)")
    p.add_argument("--out", help="output directory (default results/<preset>)")
    p.add_argument("--cache-dir", default=str(PROJECT / ".cache"))
    p.add_argument("--k1", type=int, default=20, help="Phase 1 candidates per source")
    p.add_argument("--k2", type=int, default=5, help="Phase 2 shortlist passed to the LLM")
    p.add_argument("--embedding-model", help=f"sentence-transformers model (default {EMBEDDING_MODEL})")
    p.add_argument("--llm-model", default=LLM_MODEL)
    p.add_argument("--ollama-host", default="http://localhost:11434")
    p.add_argument("--llm-workers", type=int, default=4)
    p.add_argument("--no-llm", action="store_true", help="skip Phase 3 (close calls fall back to a threshold)")
    p.add_argument("--no-tiebreak", action="store_true",
                   help="settle 1:1 conflicts with the greedy filter instead of the LLM")
    p.add_argument("--val-fraction", type=float, default=0.2)
    p.add_argument("--seed", type=int, default=13)
    p.add_argument("--target-precision", type=float, default=0.99,
                   help="validation precision the auto-accept region must reach")
    p.add_argument("--anchor-precision", type=float, default=0.97,
                   help="validation precision an anchor tier must reach to be switched on")
    p.add_argument("--reject-quantile", type=float, default=0.01,
                   help="share of recoverable validation sources the auto-reject cut may lose")
    args = p.parse_args(argv)
    custom = args.source is not None
    if custom and not (args.target and args.reference):
        p.error("--source needs --target and --reference")
    if not custom:  # a custom ontology pair takes nothing from the preset
        for key, value in PRESETS[args.preset].items():
            if getattr(args, key) is None:
                setattr(args, key, tuple(value) if isinstance(value, tuple) else str(value))
    args.custom = custom
    args.llm_rules = tuple(args.llm_rules or ())
    args.tiebreak_rules = tuple(args.tiebreak_rules) if args.tiebreak_rules else None  # None: from --prompt-text
    args.embedding_model = args.embedding_model or EMBEDDING_MODEL
    args.out = args.out or str(PROJECT / "results" / ("custom" if custom else args.preset))
    return args


def main(argv=None) -> None:
    args = parse_args(argv)
    metrics = run(args)
    t = metrics["test"]["matching"]
    print("\nTest split:")
    for key in ("phase1_only", "phase1_2", "phase1_2_3"):
        r = t[key]
        print(f"  {key:<12} P {r['precision']:.3f}  R {r['recall']:.3f}  F1 {r['f1']:.3f}")
    print(f"  accuracy on reference sources: {t['phase1_2_3']['accuracy']:.3f}")
    print(f"Outputs in {args.out}")


if __name__ == "__main__":
    main()
