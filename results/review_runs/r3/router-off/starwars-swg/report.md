# KG track: starwars-swg (swg → starwars)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 92.7 | 65.5 | 76.7 | 574 | 45 | 877 |
| Phase 1 + 2 (anchors + auto-accepts) | 92.7 | 65.3 | 76.7 | 573 | 45 | 877 |
| **Phase 1 + 2 + 3** | 91.8 | 88.3 | 90.0 | 774 | 69 | 877 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 9634 query pages: 1568 anchors (174 checked by the LLM), 0 auto-accepted, 8066 sent to the LLM, 0 rejected.
- Accept: pooled router ≥ 0.9982 (97.0% pooled validation precision); test precision of the auto-accepts -% over 0 judged.
- Reject: top-5 probability mass < 0.0086 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.2.

## LLM

8398 questions (8066 pages, 174 anchor checks, 158 classes and properties), 5226 answered by the server in this run, 0 unreadable answers, 86.1 min.

On test pages: 205 of 263 reference pages right (237 had the answer in the list); 'none' 5410 times, top-1 771, another candidate 262.

Anchor checks: the LLM proposed re-pointing 26 anchors; on validation that fixed 0 and broke 0, so the check was **not applied** (0 re-pointed). On test the proposals would fix 5 and break 0.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 67 | 55 | 5 | 75.0 | 100.0 | 100.0 | 100.0 |
| property | 148 | 103 | 20 | 100.0 | 100.0 | 100.0 | 100.0 |

Whole alignment over all reference entities (pages, classes, properties): P 92.8, R 89.0, F1 90.9.

Time: prepare 1.0 min, match 86.1 min.
