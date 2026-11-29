# KG track: starwars-swg (swg → starwars)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 92.7 | 65.5 | 76.7 | 574 | 45 | 877 |
| Phase 1 + 2 (anchors + auto-accepts) | 93.0 | 71.5 | 80.9 | 627 | 47 | 877 |
| **Phase 1 + 2 + 3** | 92.4 | 82.1 | 87.0 | 720 | 59 | 877 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 9634 query pages: 1568 anchors (174 checked by the LLM), 184 auto-accepted, 882 sent to the LLM, 7000 rejected.
- Accept: pooled router ≥ 0.9317 (97.0% pooled validation precision); test precision of the auto-accepts 96.4% over 56 judged.
- Reject: top-5 probability mass < 0.0397 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.9.

## LLM

1214 questions (882 pages, 174 anchor checks, 158 classes and properties), 848 answered by the server in this run, 0 unreadable answers, 16.3 min.

On test pages: 94 of 122 reference pages right (115 had the answer in the list); 'none' 387 times, top-1 274, another candidate 58.

Anchor checks: the LLM proposed re-pointing 24 anchors; on validation that fixed 0 and broke 0, so the check was **not applied** (0 re-pointed). On test the proposals would fix 4 and break 0.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 67 | 55 | 5 | 75.0 | 100.0 | 100.0 | 100.0 |
| property | 148 | 103 | 20 | 100.0 | 100.0 | 100.0 | 100.0 |

Whole alignment over all reference entities (pages, classes, properties): P 93.3, R 83.1, F1 87.9.

Time: prepare 1.0 min, match 16.3 min.
