"""Instance matching on the KG track: Phase 1-2 evidence and the pooled pair scorer.

For one wiki pair, :func:`prepare_pair` builds what routing needs:

- **Phase 1:** character n-gram candidates (top 20) and the exact-label and label-variant
  anchors, as for ontologies.
- **Phase 2:** dense cosine on a text of the page (label, names, types, start of the
  abstract), fused with the lexical score (weight tuned on validation Hits@1).
- **Link-based candidates:** target pages that link to the images of the source page's
  matched neighbours, weighted by idf (hub pages with more than 1,000 in-links ignored).
- **Pair features** for every (source, candidate) pair: lexical, dense and fused scores,
  name and label identities, neighbour overlap through the anchors, type compatibility
  through a class map learned from the anchors, qualifier flags, mentions in the abstract
  and the ranks of both retrievers.
- **Anchor check:** anchors whose target has "label (qualifier)" siblings, or whose
  abstract says it may refer to several things, go to the LLM with those siblings.

:func:`route_pairs` then trains one pair scorer and one router on the validation
splits of all pairs together ("pooled"), and routes every open source page:

- **accept** the top candidate when the router clears the score that reaches the target
  precision on the pooled out-of-fold validation scores,
- **reject** the page when the probability mass of its top 5 candidates is below the cut
  that loses at most ``budget`` of the pair's recoverable validation reference pages,
- otherwise send its top 5 to the LLM.

Validation sources are always scored out of fold, test sources by models fitted on the
validation split only, so test numbers are held out from every tuning step.
"""

from __future__ import annotations

import math
import random
import re
import time
from collections import Counter, defaultdict

import numpy as np
import scipy.sparse as sp
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedKFold

from kgmatch.anchors import anchor_candidates, canonical, combine
from kgmatch.kg_loader import Wiki
from kgmatch.ontology import normalise
from kgmatch.phase1_candidates import _flatten, generate_candidates
from kgmatch.phase2_embeddings import Encoder, verbalise

QUAL = re.compile(r"\s*\([^)]*\)\s*$")
DISAMBIG = re.compile(r"\b(may|can|might) (also )?refer to\b", re.I)
ANCHOR_TIERS = ["exact label", "label variant"]
FEATURES = ["lex", "dense", "fused", "name_eq", "label_eq", "canon_eq", "base_eq", "nb_out", "nb_idf",
            "nb_in", "type_local", "t_qual", "s_qual", "mention", "lex_rank", "src_len", "type_compat",
            "struct_rank", "struct_score"]
SHORTLIST = 5
HUB_IN_LINKS = 1000


def page_text(entity, page) -> str:
    """Dense text: the ontology template sentences plus the first 200 characters of the abstract."""
    ab = page.abstract[:200]
    return verbalise(entity) + (" " + ab if ab else "")


def split_sources(sources, gold, seed: int) -> tuple[set[str], set[str]]:
    """Validation = one in five reference sources and one in five of the others (seeded)."""
    rng = random.Random(seed)
    g_src = sorted(gold)
    rng.shuffle(g_src)
    others = sorted(set(sources) - set(gold))
    rng.shuffle(others)
    val = set(g_src[: len(g_src) // 5]) | set(others[: len(others) // 5])
    return val, set(sources) - val


def _text_info(wiki: Wiki) -> dict[str, dict]:
    info = {}
    for u, e in wiki.instances.items():
        page = wiki.pages[u]
        info[u] = {"names": {normalise(n) for n in e.names} - {""}, "label": normalise(e.label),
                   "canon": canonical(e.label), "base": normalise(QUAL.sub("", e.label)),
                   "qual": bool(QUAL.search(e.label)), "abs_n": " " + normalise(page.abstract) + " ",
                   "ltypes": set(e.parents), "out": page.out, "in": page.inl, "rawtypes": page.rawtypes}
    return info


def prepare_pair(S: Wiki, T: Wiki, gold: dict[str, set[str]], encoder: Encoder | None,
                 seed: int = 13, log=print) -> dict:
    """Everything routing and Phase 3 need for one pair, as plain picklable data."""
    tick = time.perf_counter()
    Sx, Tx = S.instances, T.instances
    gold = {s: {t for t in ts if t in Tx} for s, ts in gold.items() if s in Sx}
    gold = {s: ts for s, ts in gold.items() if ts}
    gold_targets = {t for ts in gold.values() for t in ts}
    val, test = split_sources(Sx, gold, seed)
    SI, TI = _text_info(S), _text_info(T)
    log(f"  {len(Sx)} query pages, {len(Tx)} target pages, {sum(map(len, gold.values()))} reference pairs; "
        f"split {len(val)} val / {len(test)} test")

    # Phase 1 ----------------------------------------------------------------
    p1 = generate_candidates(Sx, Tx, top_k=20)
    anchors = {s: t for s, (t, _) in combine(anchor_candidates(Sx, Tx), ANCHOR_TIERS).items()}
    s_uris, t_uris = sorted(Sx), sorted(Tx)
    s_strings, s_starts = _flatten(Sx, s_uris)
    t_strings, t_starts = _flatten(Tx, t_uris)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    t_mat = vec.fit_transform(t_strings).astype(np.float32).tocsr()
    s_mat = vec.transform(s_strings).astype(np.float32).tocsr()
    s_rows = {u: (a, b) for u, a, b in zip(s_uris, s_starts, np.append(s_starts[1:], len(s_strings)))}
    t_rows = {u: (a, b) for u, a, b in zip(t_uris, t_starts, np.append(t_starts[1:], len(t_strings)))}
    lex_cache = {(s, t): sc for s, c in p1.items() for t, sc in c}

    def lex(s, t):
        v = lex_cache.get((s, t))
        if v is None:
            (a, b), (c, d) = s_rows[s], t_rows[t]
            v = float((s_mat[a:b] @ t_mat[c:d].T).max()) if b > a and d > c else 0.0
            lex_cache[(s, t)] = v
        return v

    log(f"  Phase 1: {len(anchors)} anchors ({time.perf_counter() - tick:.0f}s)")

    # Phase 2 ----------------------------------------------------------------
    dense_on = encoder is not None
    s_vec, t_vec = {}, {}
    if dense_on:
        su = sorted(p1)
        tu = sorted({t for c in p1.values() for t, _ in c})
        s_vec = dict(zip(su, encoder.encode([page_text(Sx[u], S.pages[u]) for u in su])))
        t_vec = dict(zip(tu, encoder.encode([page_text(Tx[u], T.pages[u]) for u in tu])))

    def dense(s, t):
        if not dense_on:
            return 0.0
        return float(s_vec[s] @ t_vec[t]) if s in s_vec and t in t_vec else np.nan

    def fused_top(w, k=None):
        out = {}
        for s, c in p1.items():
            sc = [(t, w * l + (1 - w) * (dense(s, t) if dense_on else l)) for t, l in c]
            sc.sort(key=lambda x: (-x[1], x[0]))
            out[s] = sc[:k] if k else sc
        return out

    val_g = [s for s in gold if s in val]
    # Hits@1 of the fused top candidate per weight, on validation and on all reference sources
    # (the latter lets a held-out pair take its weight from fully labelled other pairs)
    weight_hits = {}
    if dense_on:
        grid = [round(x, 2) for x in np.arange(0, 1.0001, 0.1)]
        for w in grid:
            fl = fused_top(w, 1)
            hit = {s: bool(fl.get(s)) and fl[s][0][0] in gold[s] for s in gold}
            weight_hits[w] = (sum(hit[s] for s in val_g), len(val_g), sum(hit.values()), len(hit))
        weight = max(grid, key=lambda w: weight_hits[w][0] / max(weight_hits[w][1], 1))  # validation Hits@1
    else:
        weight = 1.0
    short0 = fused_top(weight, SHORTLIST)
    # recoverable reference sources: anchored, or the reference target is in the Phase 2 top 5.
    # All of them count in the reject budget; only open ones can be rejected.
    rec_sources = {s for s in gold if s in anchors or (short0.get(s) and any(t in gold[s] for t, _ in short0[s]))}
    n_rec_all = len(rec_sources & set(val))
    log(f"  Phase 2: dense {'on' if dense_on else 'off'}, fusion weight {weight} "
        f"({time.perf_counter() - tick:.0f}s)")

    # anchor check -----------------------------------------------------------
    t_by_base = defaultdict(set)
    for u, i in TI.items():
        t_by_base[i["base"]].add(u)

    def siblings(t):
        return {u for u in t_by_base.get(TI[t]["label"], ()) if u != t and TI[u]["qual"]}

    flagged = {s for s, t in anchors.items() if siblings(t) or DISAMBIG.search(T.pages[t].abstract[:300])}
    anchor_alts = {s: sorted({anchors[s], *siblings(anchors[s])}) for s in flagged}

    # link-based candidates -----------------------------------------------------
    T_LIST = t_uris
    T_IDX = {u: i for i, u in enumerate(T_LIST)}
    df = np.array([len(TI[u]["in"]) for u in T_LIST], dtype=np.float64)
    idf_arr = np.where((df > 0) & (df <= HUB_IN_LINKS), np.log(len(T_LIST) / np.maximum(df, 1)), 0.0)
    IDF = dict(zip(T_LIST, idf_arr))
    r_, c_ = [], []
    for i, u in enumerate(T_LIST):
        for n in TI[u]["out"]:
            j = T_IDX[n]
            if idf_arr[j] > 0:
                r_.append(i)
                c_.append(j)
    BT = sp.csr_matrix((idf_arr[c_], (r_, c_)), shape=(len(T_LIST), len(T_LIST)), dtype=np.float32).T.tocsr()
    del r_, c_

    M = dict(anchors)  # source -> target matches the link evidence starts from
    taken = set(M.values())
    struct = {}
    q_list = s_uris
    for lo in range(0, len(q_list), 256):
        block = q_list[lo:lo + 256]
        rr, cc = [], []
        for i, s in enumerate(block):
            for n in SI[s]["out"]:
                if n in M and M[n] in T_IDX:
                    rr.append(i)
                    cc.append(T_IDX[M[n]])
        if not rr:
            continue
        A = sp.csr_matrix((np.ones(len(rr), dtype=np.float32), (rr, cc)), shape=(len(block), len(T_LIST)))
        C = (A @ BT).tocsr()
        for i, s in enumerate(block):
            a, b = C.indptr[i], C.indptr[i + 1]
            if b == a:
                continue
            cols, vals = C.indices[a:b], C.data[a:b]
            kk = min(20, len(cols))
            sel = np.argpartition(-vals, kk - 1)[:kk]
            struct[s] = [(T_LIST[cols[j]], float(vals[j])) for j in sel[np.argsort(-vals[sel])]]
    if dense_on:
        missing = sorted(t for t in {t for c in struct.values() for t, _ in c} if t not in t_vec)
        if missing:
            t_vec.update(zip(missing, encoder.encode([page_text(Tx[u], T.pages[u]) for u in missing])))
            log(f"  encoded {len(missing)} link-only candidate pages")

    cands = {}
    for s in s_uris:
        if s in anchors:
            continue
        ts = [t for t, _ in p1.get(s, []) if t not in taken]
        seen = set(ts)
        ts += [t for t, _ in struct.get(s, []) if t not in taken and t not in seen]
        if ts:
            cands[s] = ts

    # class map from the anchors (TIM-style type overlap) --------------------------
    n_a, n_ab = Counter(), Counter()
    for s, t in M.items():
        for a in SI[s]["rawtypes"]:
            n_a[a] += 1
            for b in TI[t]["rawtypes"]:
                n_ab[(a, b)] += 1
    cm = defaultdict(set)
    for (a, b), n in n_ab.items():
        if n >= 3 and n / n_a[a] >= 0.3:
            cm[a].add(b)

    # pair features ------------------------------------------------------------
    srank = {s: {t: (r, v) for r, (t, v) in enumerate(c)} for s, c in struct.items()}
    rows, keys = [], []
    for s, ts in cands.items():
        si = SI[s]
        mo = {M[n] for n in si["out"] if n in M}
        mi = {M[n] for n in si["in"] if n in M}
        lex_rank = {t: r for r, (t, _) in enumerate(p1.get(s, []))}
        sr = srank.get(s, {})
        for t in ts:
            ti = TI[t]
            l = lex(s, t)
            d = dense(s, t)
            shared = mo & ti["out"]
            f = [l, d, weight * l + (1 - weight) * (d if dense_on and not np.isnan(d) else l),
                 float(bool(si["names"] & ti["names"])), float(si["label"] == ti["label"]),
                 float(si["canon"] == ti["canon"]), float(si["base"] == ti["base"]),
                 len(shared), sum(IDF.get(n, 0.0) for n in shared), len(mi & ti["in"]),
                 float(bool(si["ltypes"] & ti["ltypes"])), float(ti["qual"]), float(si["qual"]),
                 float((len(ti["base"]) > 3 and f" {ti['base']} " in si["abs_n"]) or
                       (len(si["base"]) > 3 and f" {si['base']} " in ti["abs_n"])),
                 lex_rank.get(t, 25), min(len(Sx[s].label), 60) / 60]
            if si["rawtypes"] and ti["rawtypes"] and any(a in cm for a in si["rawtypes"]):
                f.append(1.0 if any(b in ti["rawtypes"] for a in si["rawtypes"] for b in cm.get(a, ())) else -1.0)
            else:
                f.append(0.0)
            r, v = sr.get(t, (25, 0.0))
            f += [r, v]
            rows.append(f)
            keys.append((s, t))
    X = np.array(rows, dtype=np.float64).reshape(-1, len(FEATURES))
    if not dense_on:
        X[:, FEATURES.index("dense")] = np.nan
    log(f"  pair features: {len(cands)} open queries, {len(keys)} pairs ({time.perf_counter() - tick:.0f}s)")
    return {"val": val, "test": test, "gold": gold, "gold_targets": gold_targets, "anchors": anchors,
            "flagged": flagged, "anchor_alts": anchor_alts, "n_rec_all": n_rec_all, "rec_sources": rec_sources,
            "weight_hits": weight_hits, "n_queries": len(Sx), "dense": dense_on, "weight": weight, "X": X.astype(np.float32), "keys": keys, "names": FEATURES,
            "top_lexical": {s: c[0] for s, c in p1.items() if c},
            "seconds": time.perf_counter() - tick}


# --------------------------------------------------------------------------- routing


def kg_eval(pred: dict[str, str], gold: dict[str, set[str]], gold_targets: set[str], population) -> dict:
    """KG-track scoring: a pair is judged when its source is in the reference, or (as a
    false positive) when its target is; pairs touching neither are not scored."""
    tp = fp = 0
    population = set(population)
    for s, t in pred.items():
        if s not in population:
            continue
        if s in gold:
            tp += t in gold[s]
            fp += t not in gold[s]
        elif t in gold_targets:
            fp += 1
    n_ref = sum(len(gold[s]) for s in gold if s in population)
    p, r = tp / max(tp + fp, 1), tp / max(n_ref, 1)
    return {"precision": p, "recall": r, "f1": 2 * p * r / max(p + r, 1e-9), "tp": tp, "fp": fp, "reference": n_ref}


def judged(state: dict, s: str, t: str) -> bool | None:
    if s in state["gold"]:
        return t in state["gold"][s]
    return False if t in state["gold_targets"] else None


def precision_at(scores, labels, target: float, min_n: int = 20) -> float | None:
    """Lowest score whose region (everything scoring at least that) reaches *target* precision."""
    order = np.argsort(-np.asarray(scores))
    tp = n = 0
    best = None
    for i in order:
        n += 1
        tp += labels[i]
        if n >= min_n and tp / n >= target:
            best = scores[i]
    return best


def reject_threshold(open_scores, n_total: int, budget: float) -> float:
    """Score below which open queries are rejected, so that at most ``budget * n_total``
    recoverable validation reference sources (anchored ones count as kept) fall below it."""
    k = int(budget * n_total)
    if k <= 0 or not open_scores:
        return -np.inf
    xs = np.sort(np.asarray(open_scores))
    return float(xs[min(k, len(xs) - 1)])


def _pair_labels(state: dict) -> np.ndarray:
    gold, gt = state["gold"], state["gold_targets"]
    return np.array([(1 if t in gold[s] else 0) if s in gold else (0 if t in gt else -1)
                     for s, t in state["keys"]])


def _hgb(max_iter: int, **kw):
    return HistGradientBoostingClassifier(max_iter=max_iter, random_state=0, **kw)


def pooled_pair_probs(states: dict[str, dict], labelled: dict[str, set[str]] | None = None) -> dict[str, np.ndarray]:
    """Cross-fitted probabilities for every candidate pair, from one model trained on the
    labelled sources of all wiki pairs (default: each pair's validation split). Labelled
    sources are scored by 5 source folds, every other source by the model fitted on all
    labelled pairs. A pair with no labelled sources only receives scores."""
    labelled = labelled if labelled is not None else {p: st["val"] for p, st in states.items()}
    info = {}
    for p, st in states.items():
        lab = _pair_labels(st)
        own = labelled[p]
        is_val = np.array([s in own for s, _ in st["keys"]], dtype=bool)
        vs = sorted({s for s, _ in st["keys"] if s in own})
        random.Random(1).shuffle(vs)
        fold_of = {s: i % 5 for i, s in enumerate(vs)}
        folds = np.array([fold_of.get(s, -1) for s, _ in st["keys"]])
        info[p] = (st["X"].astype(np.float64), lab, is_val, folds)
    probs = {p: np.zeros(len(st["keys"])) for p, st in states.items()}

    def make():
        return _hgb(300, learning_rate=0.08)

    for k in range(5):
        tr = [(X[iv & (lab >= 0) & (f != k)], lab[iv & (lab >= 0) & (f != k)]) for X, lab, iv, f in info.values()]
        model = make().fit(np.vstack([a for a, _ in tr]), np.concatenate([b for _, b in tr]))
        for p, (X, lab, iv, f) in info.items():
            sel = f == k
            if sel.any():
                probs[p][sel] = model.predict_proba(X[sel])[:, 1]
    tr = [(X[iv & (lab >= 0)], lab[iv & (lab >= 0)]) for X, lab, iv, f in info.values()]
    full = make().fit(np.vstack([a for a, _ in tr]), np.concatenate([b for _, b in tr]))
    for p, (X, lab, iv, f) in info.items():
        if (~iv).any():
            probs[p][~iv] = full.predict_proba(X[~iv])[:, 1]
    return probs


def _router_data(state: dict, prob: np.ndarray, labelled: set[str]):
    by_s = defaultdict(list)
    for (s, t), v in zip(state["keys"], prob):
        by_s[s].append((t, float(v)))
    for c in by_s.values():
        c.sort(key=lambda x: (-x[1], x[0]))
    best_src = {}
    for s, c in by_s.items():
        if c[0][1] > best_src.get(c[0][0], (None, -1))[1]:
            best_src[c[0][0]] = (s, c[0][1])
    qs = sorted(by_s)
    RF = np.array([[c[0][1], c[1][1] if len(c) > 1 else 0.0, c[0][1] - (c[1][1] if len(c) > 1 else 0.0),
                    float(best_src[c[0][0]][0] == s), math.log1p(len(c))] for s in qs for c in [by_s[s]]])
    lab = [judged(state, s, by_s[s][0][0]) for s in qs]
    vi = [i for i, s in enumerate(qs) if s in labelled and lab[i] is not None]
    return qs, RF, lab, vi, by_s


def _n_recoverable(state: dict, labelled: set[str]) -> int:
    """Recoverable reference sources among the labelled ones (anchored, or the reference
    target in the Phase 2 top 5)."""
    if "rec_sources" in state:
        return len(state["rec_sources"] & set(labelled))
    if labelled is state["val"] or labelled == state["val"]:
        return state["n_rec_all"]  # states prepared before rec_sources was stored
    raise ValueError("this state predates the held-out settings; prepare it again (--force)")


def route_fold(states: dict[str, dict], labelled: dict[str, set[str]], accept_precision: float = 0.99,
               budget: float = 0.02, cut_from: dict[str, list[str]] | None = None, log=print) -> dict[str, dict]:
    """Pair scorer and router trained on the labelled sources of every pair in ``states``;
    each pair's reject cut from the labelled sources of the pairs in ``cut_from[pair]``
    (default: its own). Returns each pair's routing."""
    tick = time.perf_counter()
    cut_from = cut_from or {p: [p] for p in states}
    probs = pooled_pair_probs(states, labelled)
    log(f"  pooled pair scorer fitted ({time.perf_counter() - tick:.0f}s)")
    data = {p: _router_data(st, probs[p], labelled[p]) for p, st in states.items()}
    Xv = np.vstack([data[p][1][data[p][3]] for p in states if data[p][3]])
    yv = np.concatenate([np.array([data[p][2][i] for i in data[p][3]], dtype=int) for p in states])
    oof = np.zeros(len(yv))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=0).split(Xv, yv):
        oof[te] = _hgb(150).fit(Xv[tr], yv[tr]).predict_proba(Xv[te])[:, 1]
    router = _hgb(150).fit(Xv, yv)
    accept = precision_at(oof, list(yv.astype(bool)), accept_precision)
    log(f"  pooled router: {len(yv)} judged labelled queries, accept at router >= "
        f"{'none' if accept is None else round(float(accept), 4)} ({accept_precision:.0%} labelled precision)")

    out, off, open_rec, n_rec = {}, 0, {}, {}
    for p, st in states.items():
        qs, RF, lab, vi, by_s = data[p]
        score = router.predict_proba(RF)[:, 1]
        score[vi] = oof[off:off + len(vi)]
        off += len(vi)
        R = dict(zip(qs, map(float, score)))
        mass = {s: sum(v for _, v in c[:SHORTLIST]) for s, c in by_s.items()}
        open_rec[p] = [mass[s] for s in qs if s in labelled[p] and s in st["gold"]
                       and any(t in st["gold"][s] for t, _ in by_s[s][:SHORTLIST])]
        n_rec[p] = _n_recoverable(st, labelled[p]) if labelled[p] else 0
        out[p] = {"accept_threshold": accept, "accept_precision": accept_precision, "budget": budget,
                  "router": R, "mass": mass,
                  "accepted": {s: by_s[s][0][0] for s in qs if accept is not None and R[s] >= accept},
                  "ranked": {s: c[:10] for s, c in by_s.items()}}
    for p, st in states.items():
        r = out[p]
        cut = reject_threshold([m for q in cut_from[p] for m in open_rec[q]], sum(n_rec[q] for q in cut_from[p]),
                               budget)
        r["reject_threshold"] = cut
        r["llm"] = sorted(s for s in r["router"] if s not in r["accepted"] and r["mass"][s] >= cut)
        r["rejected"] = len(r["router"]) - len(r["accepted"]) - len(r["llm"])
        log(f"  {p}: {len(r['accepted'])} accepted, {len(r['llm'])} to the LLM, {r['rejected']} rejected "
            f"(mass < {cut:.4f}), {len(st['flagged'])} anchor checks")
    return out


def route_pairs(states: dict[str, dict], accept_precision: float = 0.99, budget: float = 0.02,
                log=print) -> dict[str, dict]:
    """Pooled pair scorer and router on every pair's validation split; per-pair reject cut."""
    return route_fold(states, {p: st["val"] for p, st in states.items()}, accept_precision, budget, log=log)


# --------------------------------------------------------------------------- held-out settings


def pooled_weight(train: list[dict]) -> float:
    """The dense/lexical fusion weight with the best Hits@1 over all reference sources of the
    (fully labelled) training pairs; 1.0 (lexical only) when they have no dense scores."""
    grids = [st["weight_hits"] for st in train if st.get("weight_hits")]
    if not grids:
        return 1.0
    grid = sorted(set.intersection(*(set(g) for g in grids)))
    return max(grid, key=lambda w: sum(g[w][2] for g in grids) / max(sum(g[w][3] for g in grids), 1))


def with_fusion_weight(state: dict, weight: float) -> dict:
    """A shallow copy of a pair's state whose fused feature uses another fusion weight."""
    if weight == state["weight"] or not state["dense"]:
        return state
    X = state["X"].copy()
    lex, dense = X[:, FEATURES.index("lex")], X[:, FEATURES.index("dense")]
    X[:, FEATURES.index("fused")] = weight * lex + (1 - weight) * np.where(np.isnan(dense), lex, dense)
    return {**state, "X": X, "weight": weight}


def label_free_thresholds(state: dict, routing: dict, accept_target: float = 0.97, budget: float = 0.02,
                          min_n: int = 20) -> dict:
    """Re-route one pair with thresholds set from its own scores alone (no labels).

    - **Accept** the largest group of top-scoring pages (by router score) whose mean router
      score reaches ``accept_target``, i.e. whose expected precision does (at least ``min_n``).
    - **Reject** open pages below the top-5 mass cut that loses at most ``budget`` of the
      expected matches. A page's expected matches are its top-5 probability mass, capped at
      1; the total is that over every open page plus every anchor.
    """
    R, mass = routing["router"], routing["mass"]
    order = sorted(R, key=lambda s: (-R[s], s))
    run, k = 0.0, 0
    for i, s in enumerate(order, 1):
        run += R[s]
        if i >= min_n and run / i >= accept_target:
            k = i
    accepted = {s: routing["ranked"][s][0][0] for s in order[:k]}
    expected = {s: min(1.0, m) for s, m in mass.items()}
    allowed = budget * (sum(expected.values()) + len(state["anchors"]))
    lost, cut = 0.0, -np.inf
    for s in sorted(mass, key=lambda s: (mass[s], s)):
        if lost + expected[s] > allowed:
            break
        lost += expected[s]
        cut = mass[s] + 1e-12
    llm = sorted(s for s in R if s not in accepted and mass[s] >= cut)
    return {**routing, "accepted": accepted, "llm": llm, "reject_threshold": cut,
            "accept_threshold": R[order[k - 1]] if k else None, "accept_precision": accept_target,
            "budget": budget, "rejected": len(R) - len(accepted) - len(llm), "thresholds": "label-free"}


def route_held_out(states: dict[str, dict], target: str, train: list[str], accept_precision: float = 0.99,
                   budget: float = 0.02, log=print) -> dict[str, dict]:
    """Route one pair without any of its labels. The scorer and router learn from every
    reference source of the ``train`` pairs; the target's fusion weight, auto-accept threshold
    and reject cut all come from them. Returns the routing of the target and of each training
    pair (the latter from out-of-fold scores, for picking solved examples)."""
    weight = pooled_weight([states[q] for q in train])
    sub = {q: states[q] for q in train}
    sub[target] = with_fusion_weight(states[target], weight)
    labelled = {q: states[q]["val"] | states[q]["test"] for q in train}
    labelled[target] = set()
    cut_from = {q: [q] for q in train}
    cut_from[target] = list(train)
    out = route_fold(sub, labelled, accept_precision, budget, cut_from, log)
    out[target].update(fusion_weight=weight, train_pairs=list(train))
    return out
