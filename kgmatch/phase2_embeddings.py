"""Phase 2: dense-embedding re-ranking of the Phase 1 candidates.

Mirrors the best Phase 2 (`kgsemembed`) condition on Anatomy, C4: template
natural-language verbalisation (V3) encoded with bge-large-en-v1.5 (M2),
which lifted Hits@1 from 0.755 (n-gram order) to 0.872. The re-ranked score
fuses the lexical and dense scores, ``w * lexical + (1 - w) * dense``, with
``w`` tuned on the validation split.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from kgmatch.ontology import Entity
from kgmatch.phase1_candidates import Candidates

DEFAULT_MODEL = "BAAI/bge-large-en-v1.5"


@dataclass
class Scored:
    """One candidate after Phase 2."""

    target: str
    lexical: float
    dense: float
    fused: float = 0.0


Ranked = dict[str, list[Scored]]


def verbalise(entity: Entity, max_items: int = 5) -> str:
    """Template sentences in the style of Phase 2's V3 strategy."""
    parts = [f"{entity.label}."]
    if entity.synonyms:
        parts.append("Also called " + ", ".join(entity.synonyms[:max_items]) + ".")
    if entity.parents:
        parts.append(f"{entity.label} is a kind of " + ", ".join(entity.parents[:max_items]) + ".")
    if entity.part_of:
        parts.append(f"{entity.label} is part of " + ", ".join(entity.part_of[:max_items]) + ".")
    return " ".join(parts)


class Encoder:
    """Sentence-transformers encoder with an on-disk embedding cache."""

    def __init__(self, model_name: str = DEFAULT_MODEL, cache_dir: str | Path | None = None,
                 device: str | None = None, batch_size: int = 32) -> None:
        self.model_name = model_name
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.device = device
        self.batch_size = batch_size
        self._model = None

    def _load(self):
        if self._model is None:
            import torch
            from sentence_transformers import SentenceTransformer

            device = self.device or ("mps" if torch.backends.mps.is_available()
                                     else "cuda" if torch.cuda.is_available() else "cpu")
            self._model = SentenceTransformer(self.model_name, device=device)
        return self._model

    def encode(self, texts: list[str]) -> np.ndarray:
        digest = hashlib.sha256(("\x00".join([self.model_name, *texts])).encode()).hexdigest()[:16]
        path = self.cache_dir / f"emb_{digest}.npy" if self.cache_dir else None
        if path and path.exists():
            return np.load(path)
        vectors = self._load().encode(
            texts, batch_size=self.batch_size, normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=True,
        ).astype(np.float32)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            np.save(path, vectors)
        return vectors


def score_candidates(
    candidates: Candidates,
    sources: dict[str, Entity],
    targets: dict[str, Entity],
    encoder: Encoder,
) -> Ranked:
    """Attach a dense cosine score to every Phase 1 candidate (fused score unset)."""
    s_uris = sorted(candidates)
    t_uris = sorted({t for cands in candidates.values() for t, _ in cands})
    s_vec = dict(zip(s_uris, encoder.encode([verbalise(sources[u]) for u in s_uris])))
    t_vec = dict(zip(t_uris, encoder.encode([verbalise(targets[u]) for u in t_uris])))
    return {
        s: [Scored(t, lex, float(s_vec[s] @ t_vec[t])) for t, lex in cands]
        for s, cands in candidates.items()
    }


def fuse(scored: Ranked, weight: float, keep: int | None = None) -> Ranked:
    """Re-rank by ``weight * lexical + (1 - weight) * dense`` and keep the top *keep*."""
    out: Ranked = {}
    for s, cands in scored.items():
        fused = [Scored(c.target, c.lexical, c.dense, weight * c.lexical + (1 - weight) * c.dense)
                 for c in cands]
        fused.sort(key=lambda c: (-c.fused, c.target))
        out[s] = fused[:keep] if keep else fused
    return out
