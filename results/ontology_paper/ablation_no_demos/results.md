# Ablation: the frozen settings without solved examples

**A labelled ablation.** It was run after the frozen runs, so it changes none of the paper's
headline numbers, which stay those of `results/ontology_paper/<task>` (see
`../step3_results.md`).

## What was run

The frozen settings (tag `ontology-paper-v1`) with `--demos none`. The settings are:
- placeholder text;
- the neutral "ignore" line;
- generic string rules;
- BioLORD-2023;
- gemma4:26b, digest 5571076f….

The runs are `ncit-doid-no-demos` and `neoplas-no-demos` in `configs/ontology_paper.json`
(commit 238d594). `scripts/run_ontology_paper.sh` started them on 2026-11-30:

| Run | Started | Minutes | Exit |
|---|---|---:|---:|
| NCIt → DOID | 20:46 | 48.2 | 0 |
| SNOMED CT → NCIt neoplasms | 21:34 | 92.6 | 0 |

- **The pipeline code is unchanged** since `ontology-paper-v1`. The neoplasms run's
  `run_info` records one uncommitted file, `step3/analyse.py`. That is an analysis script,
  reworked during the run so this one can reuse it, and the pipeline does not import it.
- **Only Phase 3 differs.** Every source took the same route as in the frozen run, so the
  only difference is the LLM's answers on close calls.

The numbers come from `analyse.py` (`analysis.json`), which reuses step 3's metrics and
bootstrap: source classes resampled 1,000 times with seed 0, and paired differences. It
compares three runs:
- **first:** hand-written text, the fixed "ignore" line, no examples;
- **no examples:** this ablation;
- **frozen:** the paper's runs.

So "first → no examples" is the change of text and "ignore" line, and "no examples →
frozen" is the solved examples alone.

## Test results

| Task | Metric | First | No examples | Frozen | Examples (frozen − no ex.) | Text + "ignore" line (no ex. − first) |
|---|---|---:|---:|---:|---|---|
| NCIt → DOID | test F1 | 0.928 | 0.926 | 0.925 | −0.001 (−0.005 to +0.002) | −0.002 (−0.005 to +0.001) |
| | accuracy | 0.910 | 0.904 | 0.903 | −0.001 (−0.007 to +0.005) | −0.006 (−0.011 to 0.000) |
| | benchmark F1 | 0.924 | 0.922 | 0.920 | −0.002 (−0.006 to +0.002) | −0.002 (−0.005 to +0.001) |
| | benchmark F1, ref. sources | 0.944 | 0.941 | 0.941 | 0.000 (−0.004 to +0.003) | −0.003 (−0.006 to 0.000) |
| Neoplasms | test F1 | 0.783 | 0.781 | 0.779 | −0.002 (−0.008 to +0.004) | −0.002 (−0.008 to +0.004) |
| | accuracy | 0.879 | 0.877 | 0.902 | **+0.026** (+0.018 to +0.034) | −0.002 (−0.010 to +0.006) |
| | benchmark F1 | 0.763 | 0.762 | 0.754 | **−0.008** (−0.014 to −0.001) | −0.001 (−0.007 to +0.005) |
| | benchmark F1, ref. sources | 0.879 | 0.879 | 0.893 | **+0.015** (+0.010 to +0.020) | 0.000 (−0.005 to +0.004) |

Under the benchmark protocol, the no-examples neoplasms run has precision 0.727 and recall
0.801, against the frozen run's 0.696 and 0.824.

**What the table shows:**
- **Neoplasms: the solved examples account for the whole step 3 change.** Frozen minus
  first was +0.024 accuracy, −0.009 benchmark F1 and +0.014 on reference sources. The
  examples alone give +0.026, −0.008 and +0.015. The change of text and "ignore" line moves
  no metric by more than 0.2 points.
- **NCIt → DOID: the examples change nothing on test**; every difference is within ±0.002.
  The change of text and "ignore" line costs at most 0.6 points, on accuracy.
- **Replacing the hand-written text with the placeholder costs at most 0.6 points on
  either task.** That is with the neutral "ignore" line and the generic string rules too,
  but with no solved examples.

## What the examples change

How each test close call's answer changes from the no-examples run to the frozen run:

| Task | Close calls | Change | Count |
|---|---|---|---:|
| Neoplasms | with a reference target (1,177) | none → correct | 82 |
| | | correct → none | 19 |
| | | other changes (to or from a wrong pick) | 14 |
| | without a reference target (2,003) | none → a pick | 177 |
| | | a pick → none | 60 |
| NCIt → DOID | with a reference target (1,180) | none → correct | 51 |
| | | correct → none | 45 |
| | | other changes | 8 |
| | without a reference target (811) | none → a pick | 45 |
| | | a pick → none | 21 |

**Neoplasms:**
- **On classes the reference maps,** the examples give 64 more correct answers (928 → 992).
- **On classes it leaves unmapped,** they make 117 more picks.
- **Under the benchmark,** which also counts the validation split's unmapped classes, the
  frozen run has 221 more predictions (2,933 → 3,154). Of these, 62 are correct and 159
  count as false positives.
- **Those false positives are not all wrong.** The hand check of 40 from the first runs
  suggests about two-thirds of the LLM's matches on unmapped classes are real equivalences.
  These particular picks have not been checked.

**NCIt → DOID:** the examples swap answers in both directions in about equal numbers, so
the totals hardly move.

"None" rates on test close calls, from `analysis.json`:

| Task | Close calls | First | No examples | Frozen |
|---|---|---:|---:|---:|
| NCIt → DOID | with a reference target | 15.8% | 17.3% | 16.5% |
| | without | 83.1% | 86.1% | 83.1% |
| Neoplasms | with a reference target | 17.3% | 17.8% | 12.5% |
| | without | 74.7% | 74.5% | 68.6% |

## Did step 2's validation effects hold on test?

Step 2 chose the prompt settings by accuracy on validation close calls with a reference
target:
- a pick is right when it is a reference target;
- "none" is right when no reference target is in the shortlist.

The same measure on these runs reproduces step 2's validation figures to within 0.3 points.
On test it gives:

| Task | Change | Validation close calls | Test close calls |
|---|---|---|---|
| Neoplasms | solved examples | +4.9 (+2.1 to +7.9) | **+5.7** (+4.0 to +7.4) |
| | text + "ignore" line | −2.8 (−5.1 to −0.5) | −0.4 (−2.2 to +1.4) |
| NCIt → DOID | solved examples | −2.2 (−5.1 to +0.8) | +0.5 (−1.2 to +2.1) |
| | text + "ignore" line | +2.0 (0.0 to +4.0) | −1.5 (−3.1 to 0.0) |

There are 428 validation questions on neoplasms and 495 on NCIt → DOID. On the 1,177 and
1,179 test close calls (those asked in all three runs) the picture is:
- **Only the large effect holds:** the solved examples on neoplasms, about 5 points on both
  splits.
- **The roughly 2-point per-task effects do not hold.** The neoplasms text effect shrinks
  to nothing. The two NCIt → DOID effects change sign.

That fits the step 2 rule of deciding on the pooled questions with a 1-point margin, not
per task. It also means the per-task split reported in step 2 is mostly noise, apart from
the neoplasms examples.

## For the paper

- **The generic-prompt claim is now clean on test.** Dropping the hand-written domain text
  costs at most 0.6 points on either Bio-ML task.
- **The solved examples are a trade-off on one task.** On neoplasms they raise accuracy
  (+2.6) and F1 on reference sources (+1.5), and lower the full benchmark F1 (−0.8). On
  NCIt → DOID they do nothing. Step 2's metric could not see the cost, because it scores
  only close calls with a reference target.
- **The frozen runs stay the headline, because the settings were fixed before test.**
  Choosing no examples now, on test, would be a post-hoc choice. This run is the ablation
  that shows what the examples do.

## Cost

2 h 21 min for the two runs. They needed about 6,350 new LLM answers, apart from the
validation close calls with a reference target, which were cached from step 2. Without the
examples each answer takes about 1.3 s, against 1.8 s with them.
