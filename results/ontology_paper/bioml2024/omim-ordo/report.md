# Three-phase KG matcher: results

Source `source.rdf` → target `target.rdf`; embedding model `FremyCompany/BioLORD-2023`; LLM `gemma4:26b`.

## Test split (held out from every tuning step)

| Matcher | Precision | Recall | F1 | Accuracy | Correct / predicted / reference |
|---|---:|---:|---:|---:|---|
| Phase 1 only (n-gram top-1) | 93.4 | 44.7 | 60.5 | 45.1 | 1170 / 1253 / 2615 |
| Phase 1 + 2 (fused top-1) | 84.1 | 59.8 | 69.9 | 60.3 | 1565 / 1861 / 2615 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 89.7 | 67.7 | 77.2 | 68.2 | 1771 / 1975 / 2615 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | 91.5 | 67.9 | 78.0 | 68.4 | 1776 / 1940 / 2615 |

Accuracy: share of reference source classes whose single predicted target is correct. Every matcher shares the Phase 1 anchors. When several sources claim one target, the baselines keep the most confident (greedy 1:1 filter); the full matcher asks the LLM unless an anchor claims it.

Ranking quality of the candidate lists on test reference sources (always predicts, never abstains):

| Stage | Hits@1 | MRR | Gold kept in list |
|---|---:|---:|---:|
| Phase 1: n-gram order | 74.1 | 0.795 | 90.1 (top 20) |
| Phase 2: fused re-rank | 76.4 | 0.811 | 87.1 (top 5) |

## Where Phase 3 was used (test split)

Routing: 0 accepted as Phase 1 anchors, 22 auto-accepted on a clear Phase 2 lead, 5588 sent to the LLM as close calls, 1154 auto-rejected.

Of the 5588 close calls (2483 with a reference match, 3105 without), the Phase 1 + 2 matcher decided 4434 correctly (79.3%) and the LLM 4744 (84.9%); a decision is correct when it names a reference target, or abstains where there is none. The LLM kept Phase 2's top-1 2000 times, picked another candidate 167 times and answered 'none' 3421 times.

1:1 conflicts: 214 targets were claimed by more than one source; 0 went to the anchor that claimed them and 214 were settled by the LLM, which kept the most confident claimant 145 times, picked another 23 times and rejected every claimant 46 times. Over the test claimants of those targets (135 are reference matches) the greedy filter keeps 105 right and 58 wrong pairs, the LLM tiebreak 110 right and 18 wrong.

## Settings tuned on the validation split

Validation split: 2878 source classes, 1104 with a reference match (from `input.rdf`); Hits@1 Phase 1 73.9, Phase 2 76.2.

- anchor tiers (on when validation precision ≥ 0.97): exact label off (210 at 95.2%); label variant off (277 at 94.2%); exact synonym off (452 at 91.6%); synonym variant off (517 at 91.7%)
- fusion weight (lexical share): 0.65
- auto-accept: fused ≥ 0.9940 and margin ≥ 0.00
- auto-reject: fused < 0.5674
- baseline thresholds: Phase 1 1.0000, Phase 1+2 0.8361
- 1:1 filter: **on** (validation F1 of the no-LLM matcher 0.692 with it, 0.557 without)

## All source classes (validation + test)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only | 92.8 | 44.2 | 59.9 | 44.4 |
| Phase 1 + 2 | 84.2 | 59.5 | 69.7 | 59.9 |
| Phase 1 + 2 + 3, greedy 1:1 | 89.4 | 68.1 | 77.3 | 68.5 |
| Phase 1 + 2 + 3 | 91.2 | 68.2 | 78.0 | 68.6 |

## Benchmark scoring: Bio-ML semi-supervised (training mappings ignored)

Every predicted pair is scored, as the benchmark does. *Reference sources only* keeps the predictions whose source class appears in the reference, the protocol of systems that only match those classes.

| Matcher | P | R | F1 | P, reference sources only | R | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Phase 1 only | 90.2 | 44.9 | 59.9 | 97.7 | 44.9 | 61.5 |
| Phase 1 + 2 | 79.0 | 60.0 | 68.2 | 95.2 | 60.0 | 73.7 |
| Phase 1 + 2 + 3, greedy 1:1 | 85.4 | 67.9 | 75.7 | 97.1 | 67.9 | 79.9 |
| Phase 1 + 2 + 3 | 87.8 | 68.1 | 76.7 | 97.5 | 68.1 | 80.2 |

Timings (s): load 12.8, phase1 4.8, phase2 1.4, phase3 11923.5, tiebreak 270.4
