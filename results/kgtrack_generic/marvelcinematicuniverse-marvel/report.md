# KG track: marvelcinematicuniverse-marvel (marvelcinematicuniverse → marvel)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 88.4 | 56.7 | 69.1 | 750 | 98 | 1323 |
| Phase 1 + 2 (anchors + auto-accepts) | 88.8 | 64.1 | 74.5 | 848 | 107 | 1323 |
| **Phase 1 + 2 + 3** | 86.6 | 75.9 | 80.9 | 1004 | 155 | 1323 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 17187 query pages: 1943 anchors (695 checked by the LLM), 289 auto-accepted, 2247 sent to the LLM, 12708 rejected.
- Accept: pooled router ≥ 0.9982 (97.0% pooled validation precision); test precision of the auto-accepts 91.6% over 107 judged.
- Reject: top-5 probability mass < 0.0603 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 1.0.

## LLM

3112 questions (2247 pages, 695 anchor checks, 170 classes and properties), 2945 answered by the server in this run, 0 unreadable answers, 42.7 min.

On test pages: 158 of 267 reference pages right (208 had the answer in the list); 'none' 1003 times, top-1 422, another candidate 256.

Anchor checks: the LLM proposed re-pointing 411 anchors; on validation that fixed 4 and broke 58, so the check was **not applied** (0 re-pointed). On test the proposals would fix 28 and break 216.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 55 | 46 | 2 | 100.0 | 100.0 | 100.0 | 100.0 |
| property | 147 | 124 | 11 | 95.2 | 100.0 | 100.0 | 100.0 |

Whole alignment over all reference entities (pages, classes, properties): P 87.3, R 76.1, F1 81.3.

Time: prepare 1.8 min, match 42.7 min.
