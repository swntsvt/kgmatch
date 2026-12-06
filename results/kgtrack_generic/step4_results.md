# Step 4 results: experiments without new LLM calls (2026-11-29)

The scripts are in `step4/`: `bounds.py`, `label_free_grid.py`, `replay.py`, `reprepare.py` and
`ablation_summary.py`. Every number is the mean over the five pairs, on the test split
unless it says otherwise. "Floor" is the F1 without the LLM (anchors and auto-accepts).
"Ceiling" is the F1 if every LLM answer were right. "Calls" counts page questions plus
anchor checks. Classes and properties add 1,384 calls in every setting and are left out of
that count.

## Real F1 with the LLM, replayed from the first run's saved answers

The replay rebuilds the first run's alignment exactly: 0.908 mean, the same per pair. A
routing variant can be replayed only when it shrinks the set of pages sent to the LLM.
Intervals are bootstrap 95% (1,000 resamples of test-split source pages per pair).

| Variant | Mean F1 (95% CI) | Validation F1 | Page questions |
|---|---|---:|---:|
| As run (accept 99%, budget 2%) | 0.908 (0.902–0.914) | 0.912 | 9,269 |
| Without the anchor check | 0.905 (0.899–0.912) | | 9,269 |
| Without the 1:1 step | 0.905 (0.899–0.912) | | 9,269 |
| Accept 97%, budget 2% | 0.911 (0.905–0.917) | 0.915 | 8,635 |
| Accept 99%, budget 5% | 0.898 (0.891–0.904) | 0.904 | 4,016 |
| Accept 97%, budget 5% | 0.902 (0.895–0.908) | 0.908 | 3,487 |

- **The anchor check helps memoryalpha → memorybeta most** (+0.010).
- **Classes and properties**, F1 of exact label alone against exact label plus the LLM (all
  sources): classes 0.757 against 0.916, properties 0.959 against 0.975.

## Components (bounds)

| Variant | Floor | Ceiling | Calls |
|---|---:|---:|---:|
| Default (dense scores, link-based candidates, pair scorer, hub cut 1,000) | 0.853 | 0.942 | 12,188 |
| Without the pair scorer (routing on the fused score) | 0.832 | 0.927 | 30,896 |
| Without link-based candidates | 0.864 | 0.928 (Marvel 0.831 against 0.881) | 8,557 |
| Without dense scores | 0.855 | 0.936 (Marvel 0.861) | 16,084 |
| Hub cut 250 in-links | 0.833 | 0.942 | 12,052 |
| Hub cut 4,000 in-links | 0.840 | 0.940 | 11,165 |

## Threshold sensitivity (split setting, bounds)

| Accept target | Budget 1% | Budget 2% | Budget 5% |
|---|---|---|---|
| 97% | 0.864 / 0.946, 18,405 | 0.864 / 0.941, 11,554 | 0.864 / 0.928, 6,406 |
| 99% | 0.853 / 0.947, 19,039 | 0.853 / 0.942, 12,188 | 0.853 / 0.928, 6,935 |
| 99.5% | 0.827 / 0.949, 20,259 | 0.827 / 0.944, 13,408 | 0.827 / 0.928, 8,018 |

Each cell is floor / ceiling, then calls.

## Label budget (split setting, bounds; test split unchanged)

| Labels | Floor | Ceiling | Calls |
|---|---:|---:|---:|
| 20% of the reference (default) | 0.853 | 0.942 | 12,188 |
| 10% | 0.824 | 0.941 | 11,848 |
| 5% | 0.824 | 0.950 | 47,195 |

- **At 10% and 5%, no page reaches 99% precision on the labelled pages,** so nothing is
  auto-accepted.
- **At 5%, the 2% budget rounds down to zero pages for the small pairs,** so nothing is
  rejected either. The per-pair reject cut needs about 50 recoverable labelled pages.
- **The fusion weight stays the one chosen on the full 20%,** a small advantage for the
  smaller budgets.

## Held-out setting (other pairs; bounds)

| Thresholds | Validation floor / ceiling | Test floor / ceiling | Calls |
|---|---|---|---:|
| From the training pairs (as in step 2) | 0.835 / 0.921 | 0.826 / 0.920 | 11,991 |
| Label-free, accept 99%, expected loss 2% | 0.852 / 0.938 | 0.841 / 0.935 | 23,838 |
| Label-free, accept 97%, expected loss 2% | 0.866 / 0.936 | 0.857 / 0.933 | 22,812 |
| Label-free, accept 97%, expected loss 5% | 0.866 / 0.919 | 0.857 / 0.917 | 10,709 |
| Split setting, own labels, for comparison | 0.860 / 0.941 | 0.853 / 0.942 | 12,188 |

How the label-free rules work:
- **Accept rule:** accept the largest group of top-scoring pages whose mean router score is
  at least the target.
- **Reject rule:** reject open pages below the mass cut where the expected matches lost
  stay under the budget. A page's expected matches are its top-5 probability mass, capped
  at 1; the total counts every open page plus every anchor.

What the comparison shows:
- **At equal calls, the label-free thresholds do no better than the pooled ones.** Their
  gain comes from spending about twice the calls.
- **They do fix the two pairs the pooled cut hurts.** Marvel's ceiling goes from 0.821 to
  0.877 and swg's from 0.873 to 0.898.
- **Without its own labels, a pair's scorer ranks worse:** about 0.02 lower ceiling at the
  same cost.
- **`unrelated-pairs` gives nearly the same figures as `other-pairs`.**

## Recommendation (not applied yet)

1. **Accept at 97% in both settings.** It's better on validation and test alike, with 7%
   fewer page questions, because the LLM is right on only 75–88% of reference questions.
2. **Keep the 2% budget.** Report 97% / 5% as the cheap setting.
3. **In the held-out run, use the label-free thresholds** (accept 97%, 2% expected loss).
4. **Then recheck step 3's decision 4** (no examples in the held-out setting) under that
   routing, on validation questions.

## Added 2026-12-06 (paper review item 11): the first run against the frozen run

`step4/first_run_diff.py` (no LLM; writes `step4/first_run_diff.json`) lists how the first full
run (results/kgtrack, curated text, accept 99%, mean F1 0.908) differs from the frozen split run
(names text, accept 97%, 0.911) besides the text. The prepared states are the same on every pair
apart from the config's wiki texts and timing. The first run asked 9,269 pages, the frozen run
8,635, all among the first run's; 932 of those 8,635 (11%) showed a different shortlist, because
targets of auto-accepted pages are skipped; one of the three solved examples differs on four of
the five pairs. Re-routed at 97%/2%, the first run's states send exactly the frozen run's pages to
the LLM, so the "Accept 97%, budget 2%" replay above (0.911, 0.905–0.917) is the like-for-like
comparison of the two texts: level.
