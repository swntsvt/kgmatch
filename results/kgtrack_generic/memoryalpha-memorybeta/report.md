# KG track: memoryalpha-memorybeta (memoryalpha → memorybeta)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 94.6 | 77.9 | 85.4 | 5792 | 333 | 7436 |
| Phase 1 + 2 (anchors + auto-accepts) | 94.9 | 87.7 | 91.2 | 6523 | 351 | 7436 |
| **Phase 1 + 2 + 3** | 95.9 | 93.5 | 94.7 | 6952 | 296 | 7436 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 45828 query pages: 10874 anchors (1395 checked by the LLM), 1385 auto-accepted, 1652 sent to the LLM, 31906 rejected.
- Accept: pooled router ≥ 0.9982 (97.0% pooled validation precision); test precision of the auto-accepts 97.4% over 755 judged.
- Reject: top-5 probability mass < 0.2073 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.2.

## LLM

3418 questions (1652 pages, 1395 anchor checks, 371 classes and properties), 3418 answered by the server in this run, 0 unreadable answers, 46.5 min.

On test pages: 354 of 422 reference pages right (390 had the answer in the list); 'none' 643 times, top-1 605, another candidate 82.

Anchor checks: the LLM proposed re-pointing 255 anchors; on validation that fixed 20 and broke 3, so the check was **applied** (255 re-pointed). On test the proposals would fix 95 and break 16.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 181 | 150 | 14 | 44.4 | 88.9 | 57.1 | 69.6 |
| property | 325 | 221 | 53 | 95.0 | 94.3 | 94.3 | 94.3 |

Whole alignment over all reference entities (pages, classes, properties): P 95.8, R 93.3, F1 94.5.

Time: prepare 1.5 min, match 46.5 min.
