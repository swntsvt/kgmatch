# KG track: memoryalpha-memorybeta (memoryalpha → memorybeta)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 94.6 | 77.9 | 85.4 | 5792 | 333 | 7436 |
| Phase 1 + 2 (anchors + auto-accepts) | 94.9 | 85.3 | 89.8 | 6340 | 342 | 7436 |
| **Phase 1 + 2 + 3** | 95.9 | 93.4 | 94.6 | 6943 | 296 | 7436 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 45828 query pages: 10874 anchors (1395 checked by the LLM), 1018 auto-accepted, 2019 sent to the LLM, 31906 rejected.
- Accept: pooled router ≥ 0.9997 (99.0% pooled validation precision); test precision of the auto-accepts 97.9% over 563 judged.
- Reject: top-5 probability mass < 0.2073 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.2.

## LLM

3785 questions (2019 pages, 1395 anchor checks, 371 classes and properties), 3785 answered by the server in this run, 0 unreadable answers, 51.7 min.

On test pages: 533 of 608 reference pages right (580 had the answer in the list); 'none' 666 times, top-1 884, another candidate 94.

Anchor checks: the LLM proposed re-pointing 244 anchors; on validation that fixed 20 and broke 3, so the check was **applied** (244 re-pointed). On test the proposals would fix 90 and break 14.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 181 | 150 | 14 | 44.4 | 100.0 | 71.4 | 83.3 |
| property | 325 | 221 | 53 | 95.0 | 96.2 | 94.3 | 95.2 |

Whole alignment over all reference entities (pages, classes, properties): P 95.8, R 93.2, F1 94.5.

Time: prepare 1.5 min, match 51.7 min.
