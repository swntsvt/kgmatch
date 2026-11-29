# KG track: starwars-swg (swg → starwars)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 92.7 | 65.5 | 76.7 | 574 | 45 | 877 |
| Phase 1 + 2 (anchors + auto-accepts) | 92.8 | 70.7 | 80.3 | 620 | 48 | 877 |
| **Phase 1 + 2 + 3** | 92.0 | 87.8 | 89.8 | 770 | 67 | 877 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 9634 query pages: 1568 anchors (174 checked by the LLM), 118 auto-accepted, 3140 sent to the LLM, 4808 rejected.
- Accept: pooled router ≥ 0.9982 (97.0% pooled validation precision); test precision of the auto-accepts 94.0% over 50 judged.
- Reject: top-5 probability mass < 0.0086 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.2.

## LLM

3472 questions (3140 pages, 174 anchor checks, 158 classes and properties), 3430 answered by the server in this run, 0 unreadable answers, 53.8 min.

On test pages: 152 of 188 reference pages right (175 had the answer in the list); 'none' 1815 times, top-1 573, another candidate 187.

Anchor checks: the LLM proposed re-pointing 26 anchors; on validation that fixed 0 and broke 0, so the check was **not applied** (0 re-pointed). On test the proposals would fix 5 and break 0.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 67 | 55 | 5 | 75.0 | 100.0 | 100.0 | 100.0 |
| property | 148 | 103 | 20 | 100.0 | 100.0 | 100.0 | 100.0 |

Whole alignment over all reference entities (pages, classes, properties): P 92.9, R 88.5, F1 90.6.

Time: prepare 1.0 min, match 53.8 min.
