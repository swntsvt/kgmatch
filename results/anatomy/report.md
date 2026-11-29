# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `BAAI/bge-large-en-v1.5`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 98.2 | 75.3 | 85.2 | 76.0 | 907 / 924 / 1204 |
| Phase 1 + 2 (fused top-1) | 96.8 | 86.0 | 91.1 | 86.8 | 1036 / 1070 / 1204 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 97.9 | 91.5 | 94.6 | 92.3 | 1102 / 1126 / 1204 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 98.0 | 91.7 | 94.8 | 92.5 | 1104 / 1126 / 1204 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 86.2 | 0.901 | 98.0 (top 20) |
| Phase 2: fused re-rank | 92.5 | 0.947 | 97.4 (top 5) |

## Where Phase 3 was used (test split)

Routing: 813 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 881 sent to the LLM as close calls, 496 auto-rejected.

Of the 881 close calls (352 with a reference match, 529 without), the Phase 1 + 2 matcher decided 729 correctly (82.7%) and the LLM 807 (91.6%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 330 times, picked another candidate 23 times and answered 'none' 528 times.

1:1 conflicts: 40 targets were claimed by more than one source; 29 went to the anchor that claimed them and 11 were settled by the LLM, which kept the most confident claimant 8 times, picked another 3 times and rejected every claimant 0 times. Over the test claimants of those targets (11 are reference matches) the greedy filter keeps 7 right and 3 wrong pairs, the LLM tiebreak 9 right and 1 wrong.

## Settings tuned on the validation split

Validation split: 547 source classes, 303 with a reference match; Hits@1 Phase 1 85.8, Phase 2 92.7.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (184 at 100.0%); label variant **on** (19 at 100.0%); exact synonym off (0 at 0.0%); synonym variant off (0 at 0.0%)
- fusion weight (lexical share): 0.10
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7794
- baseline thresholds: Phase 1 0.9466, Phase 1+2 0.8550
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.909 with it, 0.873 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 98.1 | 75.1 | 85.1 | 76.1 |
| Phase 1 + 2 | 96.9 | 85.9 | 91.1 | 87.0 |
| Phase 1 + 2 + 3, greedy 1:1 | 97.9 | 91.2 | 94.5 | 92.4 |
| Phase 1 + 2 + 3 | 98.1 | 91.4 | 94.6 | 92.5 |

## Benchmark scoring: OAEI (whole reference)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 98.1 | 75.1 | 85.1 | 99.7 | 75.1 | 85.7 |
| Phase 1 + 2 | 96.9 | 85.9 | 91.1 | 99.5 | 85.9 | 92.2 |
| Phase 1 + 2 + 3, greedy 1:1 | 97.9 | 91.2 | 94.5 | 99.6 | 91.2 | 95.2 |
| Phase 1 + 2 + 3 | 98.1 | 91.4 | 94.6 | 99.6 | 91.4 | 95.3 |

Timings (s): load 1.1, phase1 0.3, phase2 0.2, phase3 0.0, tiebreak 0.0
