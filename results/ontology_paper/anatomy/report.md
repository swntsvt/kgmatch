# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 98.0 | 70.4 | 82.0 | 71.0 | 848 / 865 / 1204 |
| Phase 1 + 2 (fused top-1) | 97.7 | 87.0 | 92.0 | 87.7 | 1047 / 1072 / 1204 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 98.4 | 89.6 | 93.8 | 90.4 | 1079 / 1097 / 1204 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 98.4 | 89.5 | 93.7 | 90.2 | 1077 / 1095 / 1204 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 86.2 | 0.901 | 98.0 (top 20) |
| Phase 2: fused re-rank | 94.4 | 0.960 | 98.0 (top 5) |

## Where Phase 3 was used (test split)

Routing: 755 accepted as Phase 1 anchors, 0 auto-accepted on a clear Phase 2 lead, 1071 sent to the LLM as close calls, 364 auto-rejected.

Of the 1071 close calls (434 with a reference match, 637 without), the Phase 1 + 2 matcher decided 913 correctly (85.2%) and the LLM 949 (88.6%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 351 times, picked another candidate 26 times and answered 'none' 694 times.

1:1 conflicts: 41 targets were claimed by more than one source; 27 went to the anchor that claimed them and 14 were settled by the LLM, which kept the most confident claimant 10 times, picked another 3 times and rejected every claimant 1 times. Over the test claimants of those targets (12 are reference matches) the greedy filter keeps 9 right and 2 wrong pairs, the LLM tiebreak 7 right and 2 wrong.

## Settings tuned on the validation split

Validation split: 547 source classes, 303 with a reference match; Hits@1 Phase 1 85.8, Phase 2 95.0.

- anchor tiers (on when validation precision ≥ 0.97): exact label **on** (184 at 100.0%); label variant off (8 at 100.0%); exact synonym off (0 at 0.0%); synonym variant off (8 at 100.0%)
- fusion weight (lexical share): 0.10
- auto-accept: fused ≥ 1.0100 and margin ≥ 1.00
- auto-reject: fused < 0.7226
- baseline thresholds: Phase 1 0.9842, Phase 1+2 0.8801
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.900 with it, 0.874 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 98.0 | 70.3 | 81.9 | 71.2 |
| Phase 1 + 2 | 97.7 | 86.2 | 91.6 | 87.3 |
| Phase 1 + 2 + 3, greedy 1:1 | 98.2 | 88.7 | 93.2 | 89.8 |
| Phase 1 + 2 + 3 | 98.2 | 88.5 | 93.1 | 89.6 |

## Benchmark scoring: OAEI (whole reference)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 98.0 | 70.3 | 81.9 | 99.7 | 70.3 | 82.5 |
| Phase 1 + 2 | 97.7 | 86.2 | 91.6 | 99.6 | 86.2 | 92.4 |
| Phase 1 + 2 + 3, greedy 1:1 | 98.2 | 88.7 | 93.2 | 99.6 | 88.7 | 93.8 |
| Phase 1 + 2 + 3 | 98.2 | 88.5 | 93.1 | 99.6 | 88.5 | 93.7 |

Timings (s): load 1.1, phase1 0.4, phase2 0.2, phase3 1949.3, tiebreak 15.5
