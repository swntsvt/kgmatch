# Plan: the frozen settings on the other three Bio-ML equivalence tasks (drafted 2026-12-03)

**Status (2026-12-03):** approved by the user ("Yes, as recommended": the 2024 edition only, the download, the code changes including 4b, the commits, and Table 7 moving to the Online Resources).
- This file was committed before any answer on these tasks was seen.
- **Done, before any run:** steps 1–4 below. Step 3 found a loader gap, fixed in step 4e with the user's OK ("Yes, apply it").
- **Runs:** done 2026-12-03/04 at tag `ontology-paper-v1-bioml-more`. They were scored and
  compared on 2026-12-04; see `bioml_more_results.md` (steps 5–8) and
  `bioml_more_dryrun.md`.

## Why

- **The gap a reviewer would raise.** The paper evaluates 2 of Bio-ML's 5 equivalence tasks.
  MILA, GenOM and the OAEI entries report all five.
- **The three missing tasks:**
  - OMIM → ORDO (diseases);
  - SNOMED CT → FMA, body (anatomy);
  - SNOMED CT → NCIt, pharmacology.

## Edition: 2024 (recommended)

- **2024 is the lead edition of the paper's comparison.** The official entries and MILA's
  semi-supervised figures below are on it.
- **2022 would cost no download.** All five 2022 tasks are already local, in
  `$KGMATCH_DATA_ROOT/oaei.webdatacommons.org/bio-ml-equiv-supervised/2022/`.
- **But 2022 would double the run time,** and it adds no comparison the paper needs. It stays
  optional.

| Task | 2022 classes (source → target) | Mappings, train / test | 2024 file (Zenodo 13119437) | Best official 2024 semi-supervised F1 | MILA, semi-supervised (paper) |
|---|---|---|---|---|---|
| OMIM → ORDO | 9,642 → 8,838 | 1,116 / 2,605 | `omim-ordo.zip`, 4,466,036 bytes, md5 7adf13e1… | BioGITOM 0.853 | 0.827 |
| SNOMED → FMA (body) | 24,182 → 64,726 | 2,177 / 5,079 | `snomed-fma.body.zip`, 13,219,976 bytes, md5 94c9ec76… | BioGITOM 0.923 | 0.884 |
| SNOMED → NCIt (pharm) | 16,045 → 15,250 | 1,741 / 4,062 | `snomed-ncit.pharm.zip`, 10,911,555 bytes, md5 c4ed2701… | HybridOM 0.885 | 0.858 |

**Sources:**
- **Official F1s:** the Bio-ML 2024 results pages (`equiv_match/OMIM-ORDO.html`,
  `SNOMED-FMA_Body.html`, `SNOMED-NCIT_Pharm.html`), read 2026-12-03.
- **MILA:** its Tables 3 and 4 (arXiv 2501.11441v2). These three F1s agree with its own P
  and R.
- **File sizes and MD5s:** `$KGMATCH_DATA_ROOT/zenodo/bio-ml-2024/record.json`.

## What stays fixed

- **The frozen arguments:** `common_args` of `configs/ontology_paper.json`, unchanged. That
  means placeholder text, the neutral "ignore" line, own solved examples, generic string
  rules, BioLORD-2023 (fixed for every preset in step 2, not re-chosen per task), and
  gemma4:26b with digest 5571076f….
- **The method:** the pipeline tunes its anchor tiers, fusion weight, cuts and 1:1 filter on
  each task's validation split, as for the other tasks.
- **Nothing is chosen on test,** and no rule is added for these tasks after their results are
  seen.
- **Every existing result is untouched:** 2022, 2024, Anatomy and the KG track.

## Steps

0. **Commit this plan** before any answer on these tasks is seen (needs the user's OK).
1. **Download (needs the user's OK).** The three files in the table, 28.6 MB in all, from
   Zenodo record 13119437, the official OAEI Bio-ML 2024 release (CC BY 4.0).
   - Check each file's size and MD5 against the record.
   - Unzip each into a new, empty folder under `$KGMATCH_DATA_ROOT/zenodo/bio-ml-2024/extracted/`.
   - The files are treated as data: nothing in them is run.
2. **Inspect the files** (read-only):
   - **Format:** the ontologies must be RDF/XML. If not, stop and discuss.
   - **Classes:** after the classes marked `use_in_alignment = false` are left out, the class
     counts must equal 2022's.
   - **Mappings:** are the 2024 train and test pairs equal to 2022's, pair for pair?
   - **Labels:** which label and synonym properties each ontology uses.
   - **Tags:** whether the SNOMED labels carry the semantic tag, as on neoplasms.
3. **Converter.** Add the three tasks to `TASKS` in `scripts/bioml_zenodo_to_melt.py`, with
   the file names found in step 2. Then run it; its checks must pass.
   - **Done 2026-12-03.** pharm and body passed at once. omim-ordo failed the check that every
     mapped class is a class of its ontology; see 4e. After 4e it passed.

     | Task | Classes loaded, source → target (before the `use_in_alignment` skip) | Train / test |
     |---|---|---|
     | omim-ordo | 9,648 → 9,275 | 1,116 / 2,605 |
     | pharm | 29,500 → 22,136 | 1,741 / 4,062 |
     | body | 34,418 → 88,955 | 2,177 / 5,079 |

   - **What step 2 found:**
     - The 2024 train and test pairs equal 2022's, pair for pair.
     - After the skip, the class sets equal 2022's.
     - Every 2024 SNOMED label in pharm and body ends in its semantic tag, as on neoplasms.
     - ORDO's synonyms are all in `efo:alternative_term` (12,310 in 2024).
     - OMIM has no superclasses.
     - Every 2024 ORDO class has a named superclass.
4. **Code (needs the user's OK).**
   a. **Presets** in `kgmatch/pipeline.py`:
      - `omim-ordo`, `body` and `pharm`, on the 2022 files;
      - their `-2024` variants, through the existing loop.

      Each has the same keys as the other Bio-ML presets.
   b. **Loader: read ORDO's synonyms.** ORDO keeps its synonyms in `efo:alternative_term`
      (`http://www.ebi.ac.uk/efo/alternative_term`); the 2022 ORDO has 12,271 of them. The
      loader does not read this property, so ORDO classes would be matched on their labels
      alone.
      - **Proposal:** add it to `EXACT_SYNONYM_PREDICATES`, beside FMA's and NCIt's synonym
        properties. The exact-synonym anchor tier is still gated on validation precision.
      - **Safe for existing runs.** None of the ontologies used so far contains the property
        (checked 2026-12-03 on the 2022 and 2024 NCIt → DOID and neoplasms files, and on
        Anatomy), so they all load as before.
      - **Alternatives:** read it as a related synonym (candidates and text only, never an
        anchor); or leave it out and report the gap.
   c. **Config:** runs `omim-ordo-2024`, `pharm-2024` and `body-2024` in
      `configs/ontology_paper.json`, with the role "added 2026-12-0x with the frozen
      settings".
   d. **Then:** the tests pass (plus one for 4b and one for 4e), commit, and tag
      `ontology-paper-v1-bioml-more`.
   e. **Loader: OMIM's phenotypic series (found in step 3; approved 2026-12-03).**
      - **The gap.** `load_ontology` kept only the classes of an ontology's most common namespace,
        which was meant to drop imported vocabulary classes such as `oboInOwl:ObsoleteClass`.
        OMIM has a second namespace, `http://www.omim.org/phenotypicSeries/`: 519 labelled
        disease classes in 2024 (513 in 2022). 354 of the 3,721 reference mappings use them, so
        they could never be predicted.
      - **The fix.** Also keep every class of another namespace that has an `rdfs:label` or
        `skos:prefLabel`. It is a generic rule: unlabelled imports are still left out.
      - **Safe for existing runs.** Every ontology used so far loads the same entities as at the
        last commit, checked on Anatomy and on both editions of NCIt → DOID and neoplasms; see
        "Loader check" below. pharm and body load the same way too.
      - **Result.** OMIM 2024 loads 9,648 classes, and no train or test mapping is missing a class.
5. **A dry run of Phases 1 and 2** (`--no-llm`, minutes), which gives the exact close-call
   counts.
   - **Estimate,** from close calls at 40–50% of the sources and 1.65 s per answer:

     | Task | Sources | Close calls | Time |
     |---|---:|---:|---:|
     | OMIM → ORDO | 9,642 | about 4,000 | about 1.9 h |
     | SNOMED → NCIt (pharm) | 16,045 | about 8,000 | about 3.7 h |
     | SNOMED → FMA (body) | 24,182 | about 12,000 | about 5.6 h |

     The share is about 40% (2022) without the semantic tag and 51% with it (neoplasms 2024).
     That is about 11 hours in all, possibly 8 to 15, plus first-time embeddings (FMA is the
     largest target).
   - **Gate:** if the dry run points to more than 15 hours, I ask before going on.
6. **The runs:** `scripts/run_ontology_paper.sh omim-ordo-2024 pharm-2024 body-2024`.
   - They run smallest first, in tmux `kgontopaper` under caffeinate.
   - It is one long night, possibly into the next morning.
   - Provenance goes to `run_info.<run>.json`.
7. **Scoring:**
   - our test protocol, the benchmark (every prediction) and reference sources only, with
     bootstrap intervals;
   - "none" rates;
   - the DeepOnto check: add the three runs to `deeponto_check/compare.py`.
8. **Comparison:**
   - the official 2024 semi-supervised entries above;
   - MILA's semi-supervised figures;
   - GenOM's unsupervised figures, in a note only.
9. **Write-up:** a results file next to this one, then the README, the paper and the memory
   note.

## What the paper reports, whatever the results (fixed now)

- **All three tasks,** frozen, on 2024. For each:
  - benchmark precision, recall and F1, with an interval;
  - F1 on reference sources only;
  - the best official 2024 entry and MILA.

  No task is dropped, and no run is repeated with other settings.
- **Where:**
  - one compact table in §6, one row per task, plus one paragraph; Table 4 is unchanged;
  - the abstract and introduction say "all five Bio-ML equivalence tasks";
  - the Limitations item and the reviewer point about "two of five" go.
- **Page budget:** the paper is at 25 pages with about 15 lines spare, and the new table and
  paragraph need about 16–20. So Table 7 (the solved-examples ablation) moves to Online
  Resource 1, while its bullet in §6.2 stays.
- **A fix chosen after these results** (for example, dropping the SNOMED semantic tag) can only
  be a labelled ablation, and needs the user's OK.

## Loader check (step 4e)

On 2026-12-03, the new `load_ontology` (4b and 4e) was compared with the one at commit 09f4512,
with `skipped=` as the pipeline calls it. It gave the same entities (label, synonyms, exact
synonyms, parents, part_of) and the same skipped classes on every file:

| Files | Classes loaded (source, target) |
|---|---|
| Anatomy | 2,737, 3,298 |
| NCIt → DOID, 2022 and 2024 | 6,835, 8,448 |
| Neoplasms, 2022 and 2024 | 11,271, 13,956 |
| pharm 2024 | 16,045, 15,250 |
| body 2024 | 24,182, 64,726 |

## Risks

- **SNOMED's semantic tag.** The 2024 SNOMED labels probably carry it, as on neoplasms, so the
  anchor tiers may switch off for pharm and body. That means more close calls and lower
  precision. It is reported as it is.
- **ORDO's hierarchy.** In 2022 it is mostly `part_of` restrictions: 14,442 restrictions
  against 2,551 named superclasses. In 2024 every ORDO class has a named superclass, so its
  classes get parent context in prompts. ORDO's `part_of` property (`BFO_0000050`) is not read,
  because the loader matches "part_of" in the property name. This is not changed, because reading
  it would be specific to one ontology; it is reported.
- **OMIM's context.** OMIM has no superclasses, so its classes reach the LLM with a label and
  synonyms only.
- **Pharmacology's granularity.** SNOMED's "product containing X" against NCIt's "X" is a
  granularity mismatch; it is GenOM's false-negative example. The generic prompt may refuse
  these, which costs recall.
- **FMA's size.** It is the largest target, so the first embedding pass and Phase 1 take
  longer.
- **Run time.** The step-5 gate settles it before any LLM call. Ollama and the laptop are busy
  for the whole run.

## For the user to decide

1. **Edition:** 2024 only (recommended), both, or 2022 only.
2. **The download** in step 1: three files, 28.6 MB.
3. **The code changes** in 4a–4c, especially 4b, the ORDO synonyms.
4. **The commits** in steps 0 and 4d.
5. **The page budget:** move Table 7 to the Online Resources.
