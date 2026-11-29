# KG track: marvelcinematicuniverse-marvel (marvelcinematicuniverse → marvel)

LLM `gemma4:26b`.

## Wiki pages, test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | TP | FP | Reference |
|---|---:|---:|---:|---:|---:|---:|
| Anchors only | 88.4 | 56.7 | 69.1 | 750 | 98 | 1323 |
| Phase 1 + 2 (anchors + auto-accepts) | 88.3 | 61.1 | 72.3 | 809 | 107 | 1323 |
| **Phase 1 + 2 + 3** | 68.5 | 56.0 | 61.6 | 741 | 340 | 1323 |

A predicted pair is judged only when its source or its target is in the (partial) reference.

## Routing of the query pages

- 17187 query pages: 1943 anchors (695 checked by the LLM), 258 auto-accepted, 4772 sent to the LLM, 10214 rejected.
- Accept: pooled router ≥ 0.9335 (97.0% pooled validation precision); test precision of the auto-accepts 86.8% over 68 judged.
- Reject: top-5 probability mass < 0.0176 (budget 2.0% of the recoverable validation reference pages).
- Dense scores on, fusion weight 0.3.

## LLM

5637 questions (4772 pages, 695 anchor checks, 170 classes and properties), 4698 answered by the server in this run, 0 unreadable answers, 56.7 min.

On test pages: 102 of 292 reference pages right (235 had the answer in the list); 'none' 3054 times, top-1 363, another candidate 383.

Anchor checks: the LLM proposed re-pointing 344 anchors; on validation that fixed 4 and broke 48, so the check was **applied** (344 re-pointed). On test the proposals would fix 19 and break 188.

## Classes and properties (all, no split)

Exact-label matches are kept without asking; the LLM decides the others.

| Kind | Sources | Questions | Reference | Exact label F1 | + LLM P | + LLM R | + LLM F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| class | 55 | 46 | 2 | 100.0 | 100.0 | 100.0 | 100.0 |
| property | 147 | 124 | 11 | 95.2 | 100.0 | 100.0 | 100.0 |

Whole alignment over all reference entities (pages, classes, properties): P 69.2, R 56.1, F1 62.0.

Time: prepare 1.8 min, match 56.7 min.
