"""Phase 1: character n-gram candidate generation.

Mirrors the Phase 1 (`kgcandgen`) character n-gram retriever, which was the
strongest lexical method on Anatomy (R@20 0.958, MRR 0.855): TF-IDF over
``char_wb`` 3-5-grams fitted on the target labels, cosine similarity. One
addition: every entity is indexed by its label *and* its synonyms, and an
entity pair scores the best match over all of its name pairs.
"""

from __future__ import annotations

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from kgmatch.ontology import Entity, normalise

Candidates = dict[str, list[tuple[str, float]]]


def _flatten(entities: dict[str, Entity], uris: list[str]) -> tuple[list[str], np.ndarray]:
    """Normalised names of each entity in *uris* order, plus each entity's first row."""
    strings, starts = [], []
    for uri in uris:
        starts.append(len(strings))
        names = [normalise(n) for n in entities[uri].names] or [""]
        strings.extend(dict.fromkeys(names))
    return strings, np.asarray(starts)


def generate_candidates(
    sources: dict[str, Entity],
    targets: dict[str, Entity],
    top_k: int = 20,
    ngram_range: tuple[int, int] = (3, 5),
    block: int = 512,
) -> Candidates:
    """Return the top-*k* targets for every source as ``[(target_uri, score), ...]``.

    Ties break on ascending target URI; zero-score targets are never returned.
    """
    s_uris, t_uris = sorted(sources), sorted(targets)
    s_strings, s_starts = _flatten(sources, s_uris)
    t_strings, t_starts = _flatten(targets, t_uris)

    vectoriser = TfidfVectorizer(analyzer="char_wb", ngram_range=ngram_range, sublinear_tf=True)
    t_matrix = vectoriser.fit_transform(t_strings).astype(np.float32)
    s_matrix = vectoriser.transform(s_strings).astype(np.float32)
    t_matrix_t = t_matrix.T.tocsc()

    s_ends = np.append(s_starts[1:], len(s_strings))
    candidates: Candidates = {}
    for lo in range(0, len(s_uris), block):
        hi = min(lo + block, len(s_uris))
        rows = slice(s_starts[lo], s_ends[hi - 1])
        sims = (s_matrix[rows] @ t_matrix_t).toarray()
        sims = np.maximum.reduceat(sims, t_starts, axis=1)  # best name per target
        sims = np.maximum.reduceat(sims, s_starts[lo:hi] - s_starts[lo], axis=0)  # per source
        k = min(top_k, sims.shape[1])
        for i, row in enumerate(sims):
            top = np.argpartition(-row, k - 1)[:k]
            top = top[np.lexsort((top, -row[top]))]
            candidates[s_uris[lo + i]] = [
                (t_uris[j], float(row[j])) for j in top if row[j] > 0
            ]
    return candidates
