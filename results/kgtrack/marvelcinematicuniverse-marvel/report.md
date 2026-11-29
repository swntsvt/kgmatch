# KG track: marvelcinematicuniverse-marvel (marvelcinematicuniverse → marvel)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 88.4 | 56.7 | 69.1 | 750 | 98 | 1323 |
| Phase 1 + 2 (anchors + auto-accepts) | 88.8 | 61.8 | 72.9 | 818 | 103 | 1323 |
| **Phase 1 + 2 + 3** | 86.2 | 74.5 | 79.9 | 986 | 158 | 1323 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 17187 query pages: 1943 anchors (695 checked by the LLM), 185 auto-accepted, 2351 sent to the LLM, 12708 rejected.
- Accept: pooled router ≥ 0.9997 (99.0% pooled validation precision); test precision of the auto-accepts 93.2% over 73 judged.
- Reject: top-5 probability mass < 0.0603 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 1.0.

## LLM

3216 questions (2351 pages, 695 anchor checks, 170 classes and properties), 3216 answered by the server in this run, 0 unreadable answers, 51.3 min.

On test pages: 169 of 299 reference pages right (239 had the answer in the list); 'none' 1057 times, top-1 429, another candidate 282.

Anchor checks: the LLM proposed re-pointing 407 anchors; on validation that fixed 4 and broke 54, so the check was **not applied** (0 re-pointed). On test the proposals would fix 26 and break 215.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 55 | 46 | 2 | 100.0 | 100.0 | 100.0 | 100.0 |
| property | 147 | 124 | 11 | 95.2 | 100.0 | 100.0 | 100.0 |

Whole alignment over all reference entities (pages, classes, properties): P 86.5, R 74.5, F1 80.0.

Time: prepare 11.3 min, match 51.3 min.
