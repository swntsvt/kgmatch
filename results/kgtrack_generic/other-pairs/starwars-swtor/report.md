# KG track: starwars-swtor (swtor → starwars)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 94.0 | 86.2 | 89.9 | 937 | 60 | 1087 |
| Phase 1 + 2 (anchors + auto-accepts) | 93.7 | 89.7 | 91.6 | 975 | 66 | 1087 |
| **Phase 1 + 2 + 3** | 93.5 | 91.4 | 92.5 | 994 | 69 | 1087 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 4180 query pages: 2372 anchors (309 checked by the LLM), 155 auto-accepted, 249 sent to the LLM, 1404 rejected.
- Accept: pooled router ≥ 0.9053 (97.0% pooled validation precision); test precision of the auto-accepts 80.9% over 47 judged.
- Reject: top-5 probability mass < 0.2274 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.8.

## LLM

887 questions (249 pages, 309 anchor checks, 329 classes and properties), 240 answered by the server in this run, 0 unreadable answers, 4.6 min.

On test pages: 19 of 30 reference pages right (23 had the answer in the list); 'none' 95 times, top-1 91, another candidate 15.

Anchor checks: the LLM proposed re-pointing 82 anchors; on validation that fixed 2 and broke 1, so the check was **not applied** (0 re-pointed). On test the proposals would fix 22 and break 10.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 101 | 70 | 15 | 88.9 | 100.0 | 93.3 | 96.6 |
| property | 368 | 259 | 56 | 94.3 | 98.2 | 96.4 | 97.3 |

Whole alignment over all reference entities (pages, classes, properties): P 94.0, R 92.4, F1 93.2.

Time: prepare 0.6 min, match 4.6 min.
