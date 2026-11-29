# KG track: memoryalpha-stexpanded (stexpanded → memoryalpha)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 98.2 | 84.7 | 91.0 | 1169 | 21 | 1380 |
| Phase 1 + 2 (anchors + auto-accepts) | 97.5 | 90.9 | 94.1 | 1254 | 32 | 1380 |
| **Phase 1 + 2 + 3** | 97.1 | 95.6 | 96.3 | 1319 | 39 | 1380 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 13426 query pages: 2594 anchors (346 checked by the LLM), 233 auto-accepted, 4519 sent to the LLM, 6080 rejected.
- Accept: pooled router ≥ 0.9174 (97.0% pooled validation precision); test precision of the auto-accepts 88.5% over 96 judged.
- Reject: top-5 probability mass < 0.0269 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.8.

## LLM

5221 questions (4519 pages, 346 anchor checks, 356 classes and properties), 4490 answered by the server in this run, 0 unreadable answers, 89.3 min.

On test pages: 67 of 105 reference pages right (82 had the answer in the list); 'none' 3398 times, top-1 186, another candidate 44.

Anchor checks: the LLM proposed re-pointing 18 anchors; on validation that fixed 1 and broke 0, so the check was **not applied** (0 re-pointed). On test the proposals would fix 7 and break 2.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 283 | 234 | 13 | 70.0 | 81.8 | 69.2 | 75.0 |
| property | 202 | 122 | 41 | 95.0 | 95.1 | 95.1 | 95.1 |

Whole alignment over all reference entities (pages, classes, properties): P 97.0, R 95.4, F1 96.2.

Time: prepare 0.6 min, match 89.3 min.
