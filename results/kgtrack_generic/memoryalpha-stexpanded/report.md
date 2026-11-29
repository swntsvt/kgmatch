# KG track: memoryalpha-stexpanded (stexpanded → memoryalpha)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 98.2 | 84.7 | 91.0 | 1169 | 21 | 1380 |
| Phase 1 + 2 (anchors + auto-accepts) | 98.0 | 91.4 | 94.6 | 1262 | 26 | 1380 |
| **Phase 1 + 2 + 3** | 97.9 | 95.9 | 96.9 | 1323 | 29 | 1380 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 13426 query pages: 2594 anchors (346 checked by the LLM), 187 auto-accepted, 1385 sent to the LLM, 9260 rejected.
- Accept: pooled router ≥ 0.9982 (97.0% pooled validation precision); test precision of the auto-accepts 94.8% over 97 judged.
- Reject: top-5 probability mass < 0.0720 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.4.

## LLM

2087 questions (1385 pages, 346 anchor checks, 356 classes and properties), 2087 answered by the server in this run, 0 unreadable answers, 31.8 min.

On test pages: 62 of 78 reference pages right (70 had the answer in the list); 'none' 944 times, top-1 161, another candidate 29.

Anchor checks: the LLM proposed re-pointing 32 anchors; on validation that fixed 1 and broke 0, so the check was **applied** (32 re-pointed). On test the proposals would fix 7 and break 3.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 283 | 234 | 13 | 70.0 | 81.8 | 69.2 | 75.0 |
| property | 202 | 122 | 41 | 95.0 | 95.1 | 95.1 | 95.1 |

Whole alignment over all reference entities (pages, classes, properties): P 97.6, R 95.7, F1 96.6.

Time: prepare 0.6 min, match 31.8 min.
