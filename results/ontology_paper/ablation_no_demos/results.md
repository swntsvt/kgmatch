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
| Anatomy (added 2026-12-01; see [Anatomy](#anatomy)) | 07:01 | 24.4 | 0 |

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

## Anatomy

The same ablation on the appendix task, run `anatomy-no-demos`:
- **When and how:** `scripts/run_ontology_paper.sh` started it on 2026-12-01 at 07:01. It
  took 24.4 minutes and exited with code 0.
- **Code:** commit 637ea13 (`ontology-paper-v1-6`, a clean tree). The pipeline is unchanged
  since the tag.
- **Same routes:** every source took the same route as in the frozen Anatomy run.
- **Same answers as step 2:** the 113 validation close calls asked in step 2 got the same
  answers, which came from the cache.

The numbers come from `analyse_anatomy.py` (`analysis_anatomy.json`). It reuses step 5's
metrics and the same bootstrap. The three runs are:
- **first:** `results/anatomy`;
- **no examples:** this run;
- **frozen:** `results/ontology_paper/anatomy`.

On Anatomy, "first → no examples" is more than the text: it also changes the string rules
(Phase 1) and the encoder (Phase 2). "No examples → frozen" is still the examples alone.

| Metric | First | No examples | Frozen | Examples (frozen − no ex.) | Everything else (no ex. − first) |
|---|---:|---:|---:|---|---|
| test F1 | 0.948 | 0.942 | 0.937 | −0.005 (−0.011 to +0.001) | −0.006 (−0.012 to +0.001) |
| accuracy | 0.925 | 0.910 | 0.902 | −0.008 (−0.018 to +0.002) | −0.014 (−0.024 to −0.003) |
| whole-reference F1 (OAEI) | 0.946 | 0.938 | 0.931 | **−0.007** (−0.012 to −0.001) | **−0.008** (−0.014 to −0.002) |
| whole reference, ref. sources only | 0.953 | 0.943 | 0.937 | **−0.006** (−0.011 to −0.001) | **−0.010** (−0.015 to −0.004) |
| recall+ | 0.774 | 0.726 | 0.700 | | |

On the whole reference, the no-examples run has precision 0.985 and recall 0.895. The
frozen run has 0.982 and 0.885, and the first run 0.981 and 0.914.

**The examples cause about half of the drop from the first run.**
- **Whole-reference F1:** they account for 0.7 of the 1.5 points.
- **Test F1:** Phases 1 and 2 are the same in the frozen and no-examples runs (0.920),
  0.9 points above the first run. Phase 3 then adds:
  - 3.7 points in the first run;
  - 2.2 points without the examples;
  - 1.7 points in the frozen run.
- **So the 1.1-point loss on test splits into three parts:**
  - Phases 1 and 2 gain 0.9 points;
  - the plainer text and the different close calls cost 1.5 points;
  - the examples cost 0.5 points.

**What the examples change** on Anatomy is the opposite of neoplasms: they make the LLM
answer "none" more often, on both kinds of close call.

| Test close calls | Change, no examples → frozen | Count |
|---|---|---:|
| with a reference target (434) | correct → none | 22 |
| | none → correct | 13 |
| | other changes | 3 |
| without a reference target (637) | a pick → none | 12 |
| | none → a pick | 6 |

"None" rates on test close calls with a reference target:

| Close calls | First | No examples | Frozen |
|---|---:|---:|---:|
| each run's own (352, 434, 434) | 13.4% | 20.5% | 22.6% |
| asked in all three runs (350) | 12.9% | 18.3% | 21.1% |

On the 350 shared questions, the examples add 2.8 points of "none" answers. The rest of
the change adds 5.4 points: the text, the "ignore" line and the BioLORD shortlists.

**Step 2's Anatomy check held on test, in sign.** Step 2 used Anatomy only as a check (113
validation questions; the three example questions are left out). On close calls with a
reference target:

| Change | Validation close calls | Test close calls |
|---|---|---|
| solved examples | −5.3 (−10.6 to 0.0), 113 questions | −2.5 (−5.3 to +0.2), 434; −3.4 (−6.6 to −0.3) on the 350 shared |
| everything else (text, "ignore" line, shortlists) | −3.3 (−8.7 to +1.1), 92 shared | **−5.1** (−8.3 to −2.0), 350 shared |

The validation figures for the examples reproduce step 2's exactly: 0.850 and 0.796. In
step 2 the placeholder text was 4.4 points below the hand-written one on the same
questions, with the same shortlists. On test, "everything else" also includes the change
of shortlists, so the text's own share cannot be separated from it.

**Unlike the Bio-ML tasks' 2-point effects, both Anatomy effects keep their sign on test.**
They were larger on validation (4–5 points). Step 2 still chose the examples, because it
decided on the pooled Bio-ML questions and used Anatomy only as a check. On test, that
generic choice costs Anatomy 0.5–0.7 points of F1.

## For the paper

- **The generic-prompt claim is now clean on test.** Dropping the hand-written domain text
  costs at most 0.6 points on either Bio-ML task.
- **The solved examples are a trade-off on one task.** On neoplasms they raise accuracy
  (+2.6) and F1 on reference sources (+1.5), and lower the full benchmark F1 (−0.8). On
  NCIt → DOID they do nothing. Step 2's metric could not see the cost, because it scores
  only close calls with a reference target.
- **On Anatomy the examples cost about 0.7 points** of whole-reference F1 (0.938 without,
  0.931 with). That is about half of the frozen run's drop from the hand-written run
  (0.946). The no-examples run would be 0.3 points below Matcha (0.941), but choosing it
  now would be post-hoc. The appendix reports 0.931 and can cite this ablation.
- **The frozen runs stay the headline, because the settings were fixed before test.**
  Choosing no examples now, on test, would be a post-hoc choice. This run is the ablation
  that shows what the examples do.

## Cost

2 h 21 min for the two runs. They needed about 6,350 new LLM answers, apart from the
validation close calls with a reference target, which were cached from step 2. Without the
examples each answer takes about 1.3 s, against 1.8 s with them.

The Anatomy run took 24.4 minutes, against 32.8 for the frozen run, with about 1,230 new
LLM answers.
