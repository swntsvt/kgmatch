# KG track: starwars-swtor (swtor → starwars)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 94.0 | 86.2 | 89.9 | 937 | 60 | 1087 |
| Phase 1 + 2 (anchors + auto-accepts) | 94.3 | 87.9 | 91.0 | 956 | 58 | 1087 |
| **Phase 1 + 2 + 3** | 93.7 | 92.0 | 92.9 | 1000 | 67 | 1087 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 4180 query pages: 2372 anchors (309 checked by the LLM), 64 auto-accepted, 265 sent to the LLM, 1479 rejected.
- Accept: pooled router ≥ 0.9997 (99.0% pooled validation precision); test precision of the auto-accepts 95.0% over 20 judged.
- Reject: top-5 probability mass < 0.3326 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.6.

## LLM

903 questions (265 pages, 309 anchor checks, 329 classes and properties), 903 answered by the server in this run, 0 unreadable answers, 12.4 min.

On test pages: 45 of 53 reference pages right (51 had the answer in the list); 'none' 66 times, top-1 126, another candidate 20.

Anchor checks: the LLM proposed re-pointing 98 anchors; on validation that fixed 2 and broke 2, so the check was **not applied** (0 re-pointed). On test the proposals would fix 26 and break 11.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 101 | 70 | 15 | 88.9 | 100.0 | 93.3 | 96.6 |
| property | 368 | 259 | 56 | 94.3 | 98.2 | 96.4 | 97.3 |

Whole alignment over all reference entities (pages, classes, properties): P 94.1, R 92.6, F1 93.3.

Time: prepare 0.7 min, match 12.4 min.
