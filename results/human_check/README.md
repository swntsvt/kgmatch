# Blind human check of the sampled error judgements

The paper's Section 7 rests on eight seeded samples of 30 cases, first judged by an AI assistant:
`ontology_paper/step4/manual_judgments.csv` (Bio-ML, 2022 runs) and
`kgtrack_generic/step6/manual_judgments.csv` (KG track, frozen split run). A person (one of the
supervisors) judges the same 240 cases without seeing those verdicts.

1. `make_workbook.py` writes `human_check.xlsx`: a Read me, the verdict definitions, and one sheet
   per sample with the case material and an empty verdict column (drop-down lists). It holds none
   of the assistant's verdicts. Send the reader this file only.
2. When it comes back filled in, run `score_check.py FILLED.xlsx`. It checks every verdict and case
   ID, writes `agreement.json` (agreement and Cohen's kappa per sample, pooled overall, and each
   paper figure under the assistant's, reader's and final verdicts) and `disagreements.csv`.
3. Talk the disagreements over with the reader. Cases whose verdict changes go in `settled.csv`
   (columns `case,verdict,reason`); any case not listed keeps the reader's verdict.
4. `score_check.py FILLED.xlsx --write DIR` writes both judgement files with the final verdicts,
   keeping the assistant's in `verdict_ai`/`note_ai`. Copy them over the two `manual_judgments.csv`
   files, then rerun `ontology_paper/neoplasms_reporting.py` and the paper's `make_numbers.py`.
   After that, do not rerun the two `manual_judgments.py` scripts: they would restore the
   assistant's verdicts.

Material shown to the reader, as the assistant saw it: class labels, synonyms and named parents, and
where the LLM decided, the five candidates it was shown and its stated reason (Bio-ML); page title,
type and the first 170 characters of the abstract from the 2017 data (KG). Differences: the
rule-based pattern tags are left out, and one page (anchor-22, labelled only "Legends") also shows
its address.

Needs openpyxl (installed in the kgmatch venv on 2026-12-09).

## Outcome (2026-12-12)

- The filled workbook came back on 2026-12-12, saved from Apple Numbers (which adds an "Export
  Summary" sheet and blanks the file properties). First scoring: 153 of 240 agree, pooled kappa 0.62.
  `agreement_blind.json` and `disagreements_blind.csv` keep that first scoring.
- Eight B4 verdicts ("kgmatch wrong": wrong-01, 03, 05, 06, 07, 10, 27, 30) contradicted the checker's
  own notes. The checker confirmed they meant "reference doubtful" and corrected them in the workbook
  itself, so `human_check_filled.xlsx` is now the corrected file; the emailed original is the first
  version. Nothing else changed except the wording of one note (wrong-01, same meaning).
  Rescored: 159 of 240, kappa 0.65.
- K3: the checker confirmed that "reference convention" covers title variants and redirects that
  identify the same entity, not only "/Legends" subpages and comics names. Their K3 verdicts stand.
- `settled.csv` was not needed: no verdict was settled against the checker.
- The `--write` output replaced both `manual_judgments.csv` files (the assistant's verdicts are kept in
  `verdict_ai`/`note_ai`); `ontology_paper/neoplasms_reporting.py` and the paper's `make_numbers.py`
  were rerun. The paper reads `agreement_blind.json`, `agreement.json` and `disagreements_blind.csv`
  (make_numbers.py `human_check()`), so keep all three.
