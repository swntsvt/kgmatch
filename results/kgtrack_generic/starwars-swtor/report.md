# KG track: starwars-swtor (swtor → starwars)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 94.0 | 86.2 | 89.9 | 937 | 60 | 1087 |
| Phase 1 + 2 (anchors + auto-accepts) | 94.3 | 89.1 | 91.6 | 969 | 59 | 1087 |
| **Phase 1 + 2 + 3** | 93.9 | 92.2 | 93.0 | 1002 | 65 | 1087 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 4180 query pages: 2372 anchors (309 checked by the LLM), 118 auto-accepted, 211 sent to the LLM, 1479 rejected.
- Accept: pooled router ≥ 0.9982 (97.0% pooled validation precision); test precision of the auto-accepts 94.1% over 34 judged.
- Reject: top-5 probability mass < 0.3326 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.6.

## LLM

849 questions (211 pages, 309 anchor checks, 329 classes and properties), 827 answered by the server in this run, 0 unreadable answers, 10.9 min.

On test pages: 34 of 39 reference pages right (37 had the answer in the list); 'none' 60 times, top-1 95, another candidate 16.

Anchor checks: the LLM proposed re-pointing 97 anchors; on validation that fixed 2 and broke 2, so the check was **not applied** (0 re-pointed). On test the proposals would fix 26 and break 12.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 101 | 70 | 15 | 88.9 | 100.0 | 93.3 | 96.6 |
| property | 368 | 259 | 56 | 94.3 | 98.2 | 96.4 | 97.3 |

Whole alignment over all reference entities (pages, classes, properties): P 94.2, R 92.7, F1 93.5.

Time: prepare 0.6 min, match 10.9 min.
