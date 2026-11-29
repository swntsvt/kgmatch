# KG track: memoryalpha-stexpanded (stexpanded → memoryalpha)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 98.2 | 84.7 | 91.0 | 1169 | 21 | 1380 |
| Phase 1 + 2 (anchors + auto-accepts) | 98.2 | 89.5 | 93.6 | 1235 | 23 | 1380 |
| **Phase 1 + 2 + 3** | 97.9 | 95.9 | 96.9 | 1324 | 29 | 1380 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 13426 query pages: 2594 anchors (346 checked by the LLM), 127 auto-accepted, 1445 sent to the LLM, 9260 rejected.
- Accept: pooled router ≥ 0.9997 (99.0% pooled validation precision); test precision of the auto-accepts 97.1% over 68 judged.
- Reject: top-5 probability mass < 0.0720 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.4.

## LLM

2147 questions (1445 pages, 346 anchor checks, 356 classes and properties), 2147 answered by the server in this run, 0 unreadable answers, 33.3 min.

On test pages: 91 of 105 reference pages right (99 had the answer in the list); 'none' 950 times, top-1 206, another candidate 30.

Anchor checks: the LLM proposed re-pointing 20 anchors; on validation that fixed 1 and broke 0, so the check was **applied** (20 re-pointed). On test the proposals would fix 7 and break 2.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 283 | 234 | 13 | 70.0 | 90.0 | 69.2 | 78.3 |
| property | 202 | 122 | 41 | 95.0 | 95.1 | 95.1 | 95.1 |

Whole alignment over all reference entities (pages, classes, properties): P 97.7, R 95.5, F1 96.6.

Time: prepare 0.6 min, match 33.3 min.
