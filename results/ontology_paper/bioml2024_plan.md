# Plan: the frozen settings on Bio-ML 2024 (runs done 2026-12-02)

**Status:**
- **2026-12-01:** the user approved the plan, including the download and the code change.
- **Steps 0 to 5 and the preparation for 7 and 8** are done here.
- **Step 6 done (2026-12-02):** both runs finished; steps 7 to 9 are in
  `bioml2024_results.md`.

This file was committed before any 2024 answer was seen.

## Why

- **The recent papers evaluate on the 2024 edition:** MILA, GenOM and the OAEI 2024
  entries. Our frozen runs are on 2022, so those comparisons are not like-for-like.
- **2023 and 2024 are the same for equivalence matching.** 2024 only deleted some training
  subsumption mappings.
- **From 2022 to 2023 the ontologies grew** ("locality module enrichment"). The equivalence
  mappings did not change.

| Task | 2022 classes (source → target) | 2024 classes | Equivalence mappings |
|---|---|---|---:|
| NCIt → DOID | 6,835 → 8,448 | 15,762 → 8,465 | 4,686 |
| SNOMED → NCIt neoplasms | 11,271 → 13,956 | 22,971 → 20,247 | 3,804 |

The pipeline loads exactly the 2022 counts, 6,835 / 8,448 and 11,271 / 13,956.

**What to expect on neoplasms:**
- the share of SNOMED classes with a mapping falls from 31% to about 15%;
- so the partial-reference effect should grow, and the benchmark F1 should fall.

## What stays fixed

- **The frozen arguments:** `common_args` of `configs/ontology_paper.json`, unchanged. These
  are placeholder text, the neutral "ignore" line, own solved examples, generic string
  rules, BioLORD-2023 and gemma4:26b with digest 5571076f….
- **The method:**
  - the pipeline still tunes its anchor tiers, fusion weight, cuts and 1:1 filter on each
    task's validation split, as on 2022;
  - validation is the training-mapping sources plus the same share of the unmatched
    sources, so it grows with the new classes;
  - nothing is chosen on 2024 test.
- **The 2022 results, Anatomy and the KG track** are not touched.

## Steps

0. **Commit this plan** before any 2024 answer is seen.
1. **Download (needs the user's OK).** Two files from Zenodo record 13119437, the official
   OAEI Bio-ML 2024 download (CC BY 4.0):

   | File | Size |
   |---|---:|
   | `ncit-doid.zip` | 5,928,256 bytes (5.9 MB) |
   | `snomed-ncit.neoplas.zip` | 7,158,253 bytes (7.2 MB) |

   - Check each file's MD5 against the record.
   - Unzip into a new, empty folder, `$KGMATCH_DATA_ROOT/zenodo/bio-ml-2024/`. The files are
     treated as data: nothing in them is run.
   - Not in the OAEI test-data repository: our 2022 copy came from there, but it has no 2023
     or 2024 Bio-ML version (both return 404).
2. **Inspect the files** (read-only):
   - the folder layout: per task, the two ontologies, `refs_equiv` and `refs_subs`;
   - whether the ontologies are RDF/XML, which the loader reads. If they are not, **stop
     and discuss** a loader change;
   - the class counts, which must equal the table above;
   - the split: train and test pairs should be 1,406 / 3,280 (NCIt → DOID) and 1,141 / 2,663
     (neoplasms). Report whether the pairs, not just the counts, equal 2022's.
3. **Convert (a new script, no pipeline change).** `scripts/bioml_zenodo_to_melt.py` writes
   the layout the pipeline already reads, under
   `$KGMATCH_DATA_ROOT/oaei.webdatacommons.org/bio-ml-equiv-supervised/2024/<task>/`:
   - `source.rdf` and `target.rdf`: copies of the ontologies;
   - `reference.rdf`: the test mappings, from TSV;
   - `input.rdf`: the training mappings, from TSV.

   Its checks: pair counts, and every mapped class present in the loaded ontology.
4. **Code (a small change, needs the user's OK).**
   - **New presets in `kgmatch/pipeline.py`:** `ncit-doid-2024` and `neoplas-2024`. They
     point at the 2024 folder and use BioLORD, as their 2022 presets do. Nothing else is
     per-preset: the placeholder text does not use the preset name.
   - **New config runs in `configs/ontology_paper.json`:** `ncit-doid-2024` and
     `neoplas-2024`, with the role "second evaluation on the 2024 edition, added
     2026-12-01 with the settings frozen on 2022 validation".
   - **Then:** tests pass, commit, and tag `ontology-paper-v1-bioml2024`.
5. **A dry run of Phases 1 and 2** (no LLM, minutes):
   - **What it gives:** exact close-call counts and the run time.
   - **Estimate:** at the 2022 share of close calls and seconds per answer:

     | Task | Close calls | Time |
     |---|---:|---:|
     | NCIt → DOID | about 6,600 | about 3.0 h |
     | Neoplasms | about 9,000 | about 4.6 h |

     That is about 7.5 hours in all, possibly 5 to 10.
   - **Gate:** if the dry run points to more than 10 hours, I ask before going on.
6. **The runs:**
   - `scripts/run_ontology_paper.sh ncit-doid-2024 neoplas-2024`, in tmux `kgontopaper`
     under caffeinate, best overnight;
   - provenance goes to `run_info.<run>.json`;
   - few LLM answers will come from the cache. Neoplasms has a larger target ontology,
     and the validation split changes.
7. **Scoring** (`bioml2024/analyse.py`, reusing step 3's metrics and bootstrap):
   - our test protocol, the benchmark (all predictions) and reference sources only;
   - "none" rates;
   - **2024 against 2022 on the source classes both editions share.** This shows what the
     extra classes change, apart from the new sources themselves.
   - the neoplasms partial-reference figures for 2024, as in `neoplasms_reporting.py`:
     - coverage;
     - where the false positives fall;
     - precision on reference classes.
8. **Comparison with 2024 results:**
   - the official OAEI 2024 Bio-ML entries (semi-supervised, global matching), fetched from
     the results pages;
   - Matcha-DL 2023–24, HybridOM and LogMapBio;
   - MILA's semi-supervised result;
   - GenOM, which is zero-shot, marked as a different setting.
9. **Write-up:** `bioml2024_results.md`, the README and the memory note.
10. **Optional:** a seeded sample of 30 neoplasms predictions for unmapped classes, from
    2024, to be read by hand (Claude, then a person). The new classes come from the
    locality modules, so the 2022 sample's rate may not carry over.

## Done before the runs (2026-12-01)

**Steps 1–4:**
- **Download (step 1).** Both archives match the record's sizes and MD5s: `ncit-doid.zip`
  d5d82bb5…, `snomed-ncit.neoplas.zip` 960c5869…. They were unzipped to
  `$KGMATCH_DATA_ROOT/zenodo/bio-ml-2024/`.
- **Files (step 2).** The ontologies are RDF/XML, and the class counts equal Zenodo's table.
  - **Every 2022 class is still there.** The 2024-only classes have no mapping.
  - **The train and test pairs are identical to 2022's,** pair for pair.
  - **NCIt → DOID** keeps the 2022 labels and synonyms.
  - **Neoplasms: every SNOMED label changed.** The 2024 label is the full SNOMED name with
    its semantic tag, such as "Congenital teratoma of nasopharynx (disorder)". The 2022
    label is now one of the synonyms. NCIt's labels are unchanged.
- **Converter (step 3):** `scripts/bioml_zenodo_to_melt.py`; its checks passed.
- **Code (step 4):** commit b6a0955, tag `ontology-paper-v1-bioml2024`. The smoke tests
  pass. The two KG-track tests need `pyoxigraph`, which this venv lacks.

**Dry run of Phases 1–2 (step 5):** the frozen arguments plus `--no-llm`, with output in the
scratchpad. It took 6 minutes.

| | NCIt → DOID 2024 | Neoplasms 2024 |
|---|---|---|
| Split (validation / test) | 4,715 / 11,047 | 6,405 / 16,566 |
| Anchor tiers on | exact label (777 @ 0.977), label variant (77 @ 0.987) | **none** |
| Routes: anchor / accept / LLM / reject | 2,853 / 81 / **6,083** / 6,745 | 0 / 169 / **7,944** / 14,858 |
| 1:1 filter | on | off |
| Test F1, Phase 1 only (2022) | 0.865 (0.888) | 0.721 (0.818) |
| Test F1, Phase 1 + 2 (2022) | 0.886 (0.903) | 0.704 (0.807) |

- **Run time:** 14,027 close calls. At the 2022 rate of 1.66 s and 1.83 s per answer, that
  is about 2.8 h plus 4.0 h, so about 7 hours. That is under the 10-hour gate.
- **Why neoplasms has no anchors.** The method is unchanged; the data changed.
  - **Exact label finds nothing.** It found 0 validation matches, because every SNOMED label
    now ends in a semantic tag. In 2022 it found 296, at 0.976.
  - **Exact synonym fails the 0.97 gate.** It now finds 788 validation matches, at 0.683.
    - On the classes with a training mapping it is right 538 times out of 539.
    - The other 249 matches are for classes with no mapping, 200 of them new in 2024. The
      gate counts each of these as wrong.
  - **So this is the partial-reference effect,** acting on validation, and with the
    tag change it switches the anchor tiers off.
  - **Neither cause can be fixed now** without a rule chosen after seeing 2024 data. The
    frozen runs keep the method as it is. A fix such as dropping a trailing semantic tag,
    or gating only on mapped classes, could only be a labelled ablation, and it would need
    the user's OK.

**Scoring (step 7):** `bioml2024/analyse.py` is ready and was tested on the dry-run output.
**Comparison (step 8):** the README's 2024 rows (OAEI 2024 entries, Matcha-DL 2023–24, MILA)
are the comparison set. GenOM's figure is zero-shot and is marked as such.

**The night run (step 6),** started by the user:

    scripts/run_ontology_paper.sh ncit-doid-2024 neoplas-2024

Then: `../kgsemembed/venv/bin/python results/ontology_paper/bioml2024/analyse.py`.

## Update after the DeepOnto check (2026-12-01)

The full check is in `deeponto_check/results.md`.
- **The official evaluation ignores every prediction that involves a class marked
  `use_in_alignment = false`.** In the 2024 files those are exactly the classes added in
  2023.
- **So the scored task has the same classes as 2022.** The expectation above that coverage
  falls to 15% is wrong under the official protocol.
- **Do not start the runs as configured.** The pipeline would spend about 5,050 of the
  14,027 close calls (about 2.4 h) on ignored classes, and those classes distort its
  validation tuning.
- **A change is proposed:** honour `use_in_alignment = false`. It needs the user's
  approval. After it, the dry run and the close-call estimate are redone.

**Done (2026-12-01, approved by the user).**
- **The change.** `load_ontology(path, skipped=...)` leaves out the marked classes, and
  `prepare()` uses it for both ontologies. The marked classes still name their subclasses'
  superclasses. `metrics.json` records the counts as `unused_classes`, and only when there
  are any.
- **2022 and Anatomy are unchanged.** Their files mark no class, and every loaded entity
  is identical.
- **2024 keeps exactly the 2022 classes.** The tests pass (39). The tag is
  `ontology-paper-v1-bioml2024-r2`.

**The dry run again,** in the repo venv with the LLM off. It replaces the table above:

| | NCIt → DOID 2024 | Neoplasms 2024 |
|---|---|---|
| Classes left out (source / target) | 8,927 / 17 | 11,700 / 6,291 |
| Split (validation / test) | 2,045 / 4,790, as in 2022 | 3,143 / 8,128, as in 2022 |
| Anchor tiers | as in 2022: exact label 767 @ 0.990, label variant 76 @ 1.000 | **none**: exact label 0, exact synonym 583 @ 0.928 |
| Routes: anchor / accept / LLM / reject | 2,834 / 74 / **2,894** / 1,033 (2022: 2,834 / 73 / 2,843 / 1,085) | 0 / 514 / **5,781** / 4,976 (2022: 1,561 / 247 / 4,426 / 5,037) |
| Test F1, Phase 1 only (2022) | 0.888 (0.888) | 0.803 (0.818) |
| Validation Hits@1, Phase 2 (2022) | 0.946 (0.944) | 0.954 (0.950) |

- **NCIt → DOID 2024 is the 2022 task.** It has the same classes, labels, synonyms, split
  and anchors. Only the superclass context from the added classes differs, which shifts
  the embeddings slightly and so Phase 2's tuning.
- **Neoplasms 2024 differs in one way:** the SNOMED labels carry the semantic tag, so it
  has no anchors.
- **Run time:** 8,675 close calls. At the 2022 rate that is about 1.3 h plus 2.9 h, so
  about 4.3 hours. NCIt → DOID may reuse some cached answers.
- **The scoring script and the DeepOnto check work on this dry run.** DeepOnto and
  kgmatch agree exactly, and no prediction involves an ignored class.

**The night run (step 6), now ready:**

    scripts/run_ontology_paper.sh ncit-doid-2024 neoplas-2024

It runs in the repo venv. After it: `venv/bin/python results/ontology_paper/bioml2024/analyse.py`,
then `deeponto_check/compare.py` with `JAVA_HOME` set. The 2024 runs are already in
`compare.py`'s list.

## For the user to decide

- **The download:** the two files in step 1, 13.1 MB in all.
- **The code change:** the two presets and two config runs in step 4, plus the converter
  in step 3.
- **Which edition leads the paper's comparison table.** My recommendation:
  - 2024, for the comparison with published systems, because most current systems report
    there;
  - keep 2022 as well, with its own entries;
  - both are frozen runs, so neither is post-hoc.
- **Step 10,** the optional hand-check sample on 2024.

## Risks

- **The ontology format** (step 2) may need a loader change. If so, I'll stop and discuss.
- **Class IRIs may differ between editions.** If they do, the shared-source comparison in
  step 7 matches by IRI where possible, and the mismatch is reported.
- **Run time** could exceed the estimate. The dry run in step 5 settles it before any LLM
  call.
- **The 2024 split may not equal 2022's.** If the train and test pairs differ, the
  shared-source comparison in step 7 is limited to sources in the same split.
