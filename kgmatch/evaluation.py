"""Ranking and matching metrics against an OAEI reference alignment."""

from __future__ import annotations

from collections.abc import Iterable

Gold = dict[str, set[str]]


def _gold_sources(gold: Gold, sources: Iterable[str]) -> list[str]:
    return [s for s in sources if s in gold]


def recall_at_k(ranked: dict[str, list[str]], gold: Gold, sources: Iterable[str], k: int) -> float:
    """Share of reference sources with a gold target in their top *k*."""
    population = _gold_sources(gold, sources)
    hits = sum(bool(set(ranked.get(s, [])[:k]) & gold[s]) for s in population)
    return hits / len(population) if population else 0.0


def mrr(ranked: dict[str, list[str]], gold: Gold, sources: Iterable[str]) -> float:
    """Mean reciprocal rank of the best-ranked gold target (0 when not listed)."""
    population = _gold_sources(gold, sources)
    total = 0.0
    for s in population:
        for rank, t in enumerate(ranked.get(s, []), 1):
            if t in gold[s]:
                total += 1 / rank
                break
    return total / len(population) if population else 0.0


def accuracy(predicted: dict[str, str], gold: Gold, sources: Iterable[str]) -> float:
    """Share of reference sources whose single predicted target is a gold target."""
    population = _gold_sources(gold, sources)
    hits = sum(predicted.get(s) in gold[s] for s in population)
    return hits / len(population) if population else 0.0


def precision_recall_f1(predicted: dict[str, str], gold: Gold, sources: Iterable[str]) -> dict[str, float]:
    """OAEI-style P/R/F1 over (source, target) pairs, restricted to *sources*."""
    sources = set(sources)
    pred_pairs = {(s, t) for s, t in predicted.items() if s in sources}
    gold_pairs = {(s, t) for s in sources & gold.keys() for t in gold[s]}
    tp = len(pred_pairs & gold_pairs)
    p = tp / len(pred_pairs) if pred_pairs else 0.0
    r = tp / len(gold_pairs) if gold_pairs else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": p, "recall": r, "f1": f1, "tp": tp,
            "predicted": len(pred_pairs), "reference": len(gold_pairs)}
