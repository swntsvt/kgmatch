# Ontology pipeline, step 2: decision rules (fixed before any answer was seen)

Written on 2026-11-30, after counting the questions but before any variant was run. The
script `step2_select.py` applies these rules mechanically.

## Data

- **Tasks that decide:** Bio-ML NCIt → DOID and SNOMED → NCIt neoplasms, 2022 edition,
  semi-supervised setting. Their validation split is the sources of the training mappings
  (`input.rdf`) plus 30% of the unmatched sources.
- **Routing:** the generic string rules (`--string-rules generic`), with each task's
  validation-chosen encoder (BioLORD-2023), tuned and routed as in the pipeline with no LLM.
- **Questions:** the validation close calls (sources routed to the LLM) whose source has a
  reference target:
  - NCIt → DOID: 495;
  - neoplasms: 428;
  - 923 in all.

  The up to three solved-example sources per task (rule D3) are removed from every variant's
  questions, so all variants answer the same questions.
- **Anatomy** (95 questions, its 20% validation split) is run alongside as a check. It does
  not take part in any decision.

## Metric

A question is **right** when the LLM picks a reference target. It is also right when the
LLM answers none and no reference target is in the shortlist. An unreadable answer counts
as none.

**Accuracy** is the share of right answers, pooled over the two Bio-ML tasks; per-task
figures are reported too. Each difference between two variants is paired over the same
questions, with a bootstrap 95% interval (1,000 resamples of questions, seed 0).

## Decisions, in order

**D4. Encoder (no LLM).** For every preset, choose the encoder with the higher validation
Hits@1 after Phase 2, among `BAAI/bge-large-en-v1.5` and `FremyCompany/BioLORD-2023`. A tie
goes to bge-large, the general one. This is the rule the Bio-ML presets already followed;
it is now applied to Anatomy too, before its check runs.

**D1. Prompt text** (`--prompt-text`): `placeholder`, `names` and `generic`, each with the
fixed "ignore" wording and no solved examples.
- **Choose the most accurate.** If a simpler variant is within 1 point of it, choose the
  simpler one. From simplest: placeholder, names, generic.
- **`curated` is run for reference only and cannot be chosen.** If it beats the choice by
  more than 3 points, the write-up says that the hand-written text carries information the
  generic text lacks.

**D2. "Ignore" wording** (`--ignore-rule`), with D1's choice: `fixed` (species, spelling,
word order, abbreviation, Latin versus English) against `neutral` (spelling, word order,
abbreviation). Choose `neutral` unless `fixed` is more than 1 point better.

**D3. Solved examples** (`--demos`), with D1 and D2's choices: three of the task's own
validation close calls (`pick_demos`, seed 13: answer 1, a lower answer, none) against none.
Keep the examples only if they are more than 1 point better.

## Not decided here

- **The tiebreak prompt** uses D1 and D2's choices; it gets no solved examples. It is not
  scored here, because validation conflicts are few.
- **Validation sources with no reference target are not scored.** Their "right" answer is
  unknown under a partial reference. The final runs report how often the LLM answers none on
  them.
