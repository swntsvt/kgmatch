# How the paper reports SNOMED CT → NCIt neoplasms

**Decision (2026-12-01, the user):** neoplasms is reported as a finding about partial
references.
- **The method stays frozen.** There is no routing or prompt change after test.
- **The official Bio-ML score stays the reported score.** The other figures explain it.

Every number below comes from `neoplasms_reporting.py` (`neoplasms_reporting.json`). It reads
the frozen run's saved outputs and step 4's hand verdicts. The intervals are those of step 3
(bootstrap) and step 4 (Wilson).

## What the paper reports

| Protocol | Matcher | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| Bio-ML benchmark (official) | **kgmatch, frozen** | 0.696 | 0.824 | **0.754** (0.741–0.767) |
| | kgmatch, Phase 1 only | 0.853 | 0.781 | 0.815 |
| | Matcha-DL, best 2022 entry | 0.956 | 0.615 | 0.748 |
| Reference sources only | **kgmatch, frozen** | 0.976 | 0.824 | **0.893** (0.883–0.904) |
| | kgmatch, Phase 1 only | 0.961 | 0.781 | 0.862 |
| Benchmark, unmapped classes counted at the sampled rate | kgmatch, frozen | ≈0.86 (0.81–0.91) | – | – |

## The finding and its evidence

**1. The reference covers under a third of the source classes.**
- 3,450 of the 11,271 SNOMED classes (30.6%) have a mapping:
  - 2,488 are in `reference.rdf`, the test mappings;
  - 1,096 are in `input.rdf`, the training mappings;
  - 134 are in both.
- The other 7,821 have none.

**2. Almost every false positive is a prediction for a class with no mapping.** The
benchmark counts 960 false positives:

| Kind | Count |
|---|---:|
| a class with no mapping at all | **889** (93%) |
| a class with only a training mapping, given another target | 16 |
| a wrong target for a class in the reference | 55 |

On the classes in the reference, the frozen run is **97.6% precise** (2,194 of 2,249).

**3. Most of those predictions look right.**
- **The sample:** 30 of them, drawn from the test split with seed 0. Claude judged 18
  equivalent, 7 a broader target, 3 a narrower target, 1 wrong and 1 unclear (step 4,
  section 3).
- **The estimate:** counting the 889 at that rate (0.60, Wilson 0.42–0.75) puts benchmark
  precision at about 0.86 (0.81–0.91), not the measured 0.696.
- **It is strict:** broader and narrower targets count as wrong.
- **An earlier check agrees:** in the first runs' hand check of 40 validation matches, 27
  were equivalent (68%).

**4. The protocol reverses the ranking of kgmatch's own variants.**
- **Phase 1 alone against the full pipeline:**
  - under the benchmark, Phase 1 alone is ahead (0.815 against 0.754);
  - on reference sources, it is behind (0.862 against 0.893);
  - Phase 3 adds 115 correct pairs (2,079 → 2,194) and 631 predictions outside the
    reference (274 → 905).
- **The solved examples** (the labelled ablation) move the two protocols in opposite
  directions: −0.008 under the benchmark, +0.015 on reference sources.
- **What this means:** under a partial reference, a change that maps more classes is
  penalised for each correct mapping the reference lacks. So the benchmark favours
  matchers that abstain on unmapped classes.

**5. Recall has a ceiling of its own.**
- 139 of the 2,488 test-reference classes (5.6%) have 2 to 7 targets in `reference.rdf`.
  So a matcher that predicts one target per class can reach recall 0.934 at most. The
  frozen run reaches 0.824.
- Step 4's figure of 240 classes and a 0.883 cap is under our test protocol. That protocol
  also counts the training mappings of the 134 classes that appear in both files.

## Draft text for the paper

> On SNOMED CT → NCIt neoplasms the full pipeline scores 0.754 F1 under the Bio-ML protocol
> (P 0.696, R 0.824), level with the best 2022 entry (Matcha-DL, 0.748). Phase 1 alone
> scores 0.815. The order reverses when only source classes in the reference are scored
> (0.893 against 0.862). The reason is the reference's coverage. Only 31% of the SNOMED
> classes have a mapping, and 889 of the pipeline's 960 false positives are predictions for
> classes without one. On classes with a mapping the pipeline is 97.6% precise. In a seeded
> sample of 30 predictions for unmapped classes, 18 were judged equivalent, 10 a broader or
> narrower class and 1 wrong. Counting only the equivalent ones, precision would be about
> 0.86 (0.81–0.91) rather than 0.70. Under a partial reference, every correct mapping the
> reference lacks is scored as an error, so the protocol favours matchers that abstain on
> unmapped classes.

## What the paper should not claim

- **No corrected F1.** The true number of correct pairs is unknown, so recall cannot be
  re-estimated. Only precision is.
- **No re-ranking of other systems.** Their outputs were not re-scored. The comparison with
  published systems stays under the official protocol, where the frozen run is level with
  Matcha-DL.
- **No final verdicts yet.** One reader (Claude) judged the sample. A person must check it
  before it is cited (see below).

## Before submission

- **A person checks the 30 neoplasms verdicts** in `step4/manual_judgments.csv` (ids
  `outside_neoplas-*`), ideally with a second reader so that agreement can be reported.
  The other 90 verdicts are cited less centrally, but need the same check.
- **A larger sample is optional.** With 30 cases the equivalent rate's interval is 0.42–0.75.
  About 100 cases would narrow the precision estimate to about ±0.03.
