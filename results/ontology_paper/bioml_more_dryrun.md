# Dry run of the three added Bio-ML 2024 tasks (step 5 of bioml_more_plan.md), 2026-12-03

- Code: tag `ontology-paper-v1-bioml-more` (622a56b), clean tree.
- Command: each run's frozen arguments (`scripts/ontology_paper.py --print-args <run>`) plus `--no-llm`.
  Output went to the session scratchpad, not to `results/`.
- Purpose: the exact close-call counts, to decide the 15-hour gate before any LLM call.
- **Note:** a `--no-llm` run also prints Phase 1+2 scores. None was used for any choice; the
  settings were frozen and committed before the dry run.

| Run | Sources (val / test) | Anchor tiers on (validation matches @ precision) | Routing over both splits (anchor / accept / LLM / reject) | 1:1 conflicts for the LLM | Dry-run time |
|---|---|---|---|---:|---:|
| omim-ordo-2024 | 9,642 (2,878 / 6,764) | none (best: exact label 210 @ 0.952) | 0 / 43 / 7,988 / 1,611 | up to 484 | 74 s |
| pharm-2024 | 16,045 (4,721 / 11,324) | exact synonym (1,061 @ 0.993) | 3,522 / 0 / 5,107 / 7,416 | 0 (1:1 filter off) | 159 s |
| body-2024 | 24,182 (6,544 / 17,638) | exact synonym (1,343 @ 0.981), synonym variant (100 @ 0.990) | 5,324 / 0 / 10,839 / 8,019 | 0 (1:1 filter off) | 399 s |

- **Close calls in all:** 23,934, plus up to 484 tiebreak questions.
- **Estimate:** the whole neoplas-2024 run took 153 min for 5,781 close calls, 1.59 s each. At
  that rate these three take about 11 hours (9.5–13). That is under the 15-hour gate, so the
  runs went ahead as planned.
- **On OMIM no anchor tier passes its gate** (0.97), so nearly every source is a close call (83%).
  On pharm and body the SNOMED semantic tag switches off the label tiers, as on neoplasms 2024,
  but the exact-synonym tier passes.
