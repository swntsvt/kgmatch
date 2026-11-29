# KG track: memoryalpha-memorybeta (memoryalpha → memorybeta)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 94.6 | 77.9 | 85.4 | 5792 | 333 | 7436 |
| Phase 1 + 2 (anchors + auto-accepts) | 94.6 | 85.3 | 89.8 | 6346 | 359 | 7436 |
| **Phase 1 + 2 + 3** | 94.6 | 92.9 | 93.8 | 6910 | 391 | 7436 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 45828 query pages: 10874 anchors (1395 checked by the LLM), 1352 auto-accepted, 9471 sent to the LLM, 24120 rejected.
- Accept: pooled router ≥ 0.9057 (97.0% pooled validation precision); test precision of the auto-accepts 95.1% over 586 judged.
- Reject: top-5 probability mass < 0.0333 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.8.

## LLM

11236 questions (9470 pages, 1395 anchor checks, 371 classes and properties), 9293 answered by the server in this run, 0 unreadable answers, 183.5 min.

On test pages: 570 of 733 reference pages right (659 had the answer in the list); 'none' 6387 times, top-1 971, another candidate 204.

Anchor checks: the LLM proposed re-pointing 234 anchors; on validation that fixed 20 and broke 4, so the check was **not applied** (0 re-pointed). On test the proposals would fix 93 and break 12.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 181 | 150 | 14 | 44.4 | 88.9 | 57.1 | 69.6 |
| property | 325 | 221 | 53 | 95.0 | 94.3 | 94.3 | 94.3 |

Whole alignment over all reference entities (pages, classes, properties): P 94.6, R 92.8, F1 93.7.

Time: prepare 1.5 min, match 183.5 min.
