# kgmatch: a three-phase knowledge graph matcher

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25123127.svg)](https://doi.org/10.5281/zenodo.25123127)

An end-to-end ontology/KG matcher that chains the two earlier phases of this
study and adds an LLM as the final judge:

| Phase | What it does | Carried over from |
|---|---|---|
| 1. Anchors and candidates | String-identity **anchors** in four tiers (exact label, regex label variant, exact synonym, regex synonym variant), each switched on per dataset by its validation precision; TF-IDF over `char_wb` 3-5-grams of every label **and synonym**, top-20 targets per source | `kgcandgen`: the character n-gram retriever was the best lexical method on Anatomy (R@20 0.958, MRR 0.855); its `exact_match` baseline (there a floor, here an anchor) |
| 2. Embedding re-ranking | Each class verbalised as template sentences (label, synonyms, is-a, part-of), encoded with a sentence-transformers model; fused score `w·lexical + (1−w)·dense`; shortlist of 5 | `kgsemembed`: condition C4 (V3 template NL × M2 bge-large) was the best condition on Anatomy (Hits@1 0.755 → 0.872 over the n-gram order) |
| 3. LLM adjudication | Only for close calls: the LLM sees the source and its shortlist (label, synonyms, parents, part-of) and picks one candidate or none. When several sources claim the same target, it also picks which of them keeps it (**1:1 tiebreak**) | the planned Phase 3, local generation with Ollama (`gemma4:26b`) |

Three datasets are wired in as presets:

| Preset | Task | Source → target classes | Reference | Encoder |
|---|---|---|---|---|
| `anatomy` | OAEI Anatomy: Adult Mouse Anatomy → NCI Thesaurus anatomy | 2,737 → 3,298 | 1,516 pairs, complete | `BAAI/bge-large-en-v1.5` |
| `ncit-doid` | Bio-ML 2022 (supervised): NCIt diseases → Human Disease Ontology | 6,835 → 8,448 | 3,280 test pairs (`reference.rdf`) + 1,406 training pairs (`input.rdf`) | `FremyCompany/BioLORD-2023` |
| `neoplas` | Bio-ML 2022 (supervised): SNOMED CT neoplasms → NCIt neoplasms | 11,271 → 13,956 | 2,663 test pairs + 1,141 training pairs; only 31% of SNOMED classes have one (3,450 of 11,271) | `FremyCompany/BioLORD-2023` |
| `omim-ordo` | Bio-ML 2022 (supervised): OMIM → Orphanet Rare Disease Ontology | 9,642 → 8,838 | 2,605 test pairs + 1,116 training pairs | `FremyCompany/BioLORD-2023` |
| `pharm` | Bio-ML 2022 (supervised): SNOMED CT pharmacology → NCIt pharmacology | 16,045 → 15,250 | 4,062 test pairs + 1,741 training pairs | `FremyCompany/BioLORD-2023` |
| `body` | Bio-ML 2022 (supervised): SNOMED CT body → FMA body | 24,182 → 64,726 | 5,079 test pairs + 2,177 training pairs | `FremyCompany/BioLORD-2023` |

Each Bio-ML preset has a `-2024` variant (for example `pharm-2024`) on the Bio-ML 2024 files,
converted from Zenodo by `scripts/bioml_zenodo_to_melt.py`. The 2024 files have the same
mappings and split. Their added context classes (`use_in_alignment = false`) are left out.

## Results (test splits, held out from every tuning step)

| Dataset | Phase 1 only | Phase 1 + 2 | Phase 1 + 2 + 3 |
|---|---:|---:|---:|
| Anatomy, F1 | 0.852 | 0.911 | **0.948** |
| NCIt-DOID, F1 | 0.888 | 0.903 | **0.928** |
| Neoplasms, F1 | **0.818** | 0.807 | 0.783 |
| Anatomy, accuracy | 0.760 | 0.868 | **0.925** |
| NCIt-DOID, accuracy | 0.848 | 0.874 | **0.910** |
| Neoplasms, accuracy | 0.860 | 0.826 | **0.879** |

Accuracy is the share of reference source classes whose single predicted
target is correct.

These runs used the first runs' hand-written per-dataset text and string rules,
which are now `--prompt-text curated --string-rules curated`, and bge-large for Anatomy.
The generic defaults were chosen on validation in step 2
([results/ontology_step2/step2_results.md](results/ontology_step2/step2_results.md)) and
frozen for the paper in [configs/ontology_paper.json](configs/ontology_paper.json) (tag
`ontology-paper-v1`; the paper plan is in
[results/ontology_audit/audit.md](results/ontology_audit/audit.md)).

**Frozen runs for the paper (2026-11-30).** The generic settings were run by
`scripts/run_ontology_paper.sh`, with results in `results/ontology_paper/` and the
write-up in
[results/ontology_paper/step3_results.md](results/ontology_paper/step3_results.md).
Phase 1 + 2 + 3 on the test splits, with 95% bootstrap intervals and the difference from
the hand-written runs above:

| Task | Metric | Frozen (generic) | Frozen − first |
|---|---|---:|---:|
| NCIt-DOID | F1 | 0.925 (0.918–0.932) | −0.003 |
| | accuracy | 0.903 (0.893–0.914) | −0.006 |
| | benchmark F1 | 0.920 (0.913–0.927) | −0.004 |
| Neoplasms | F1 | 0.779 (0.767–0.791) | −0.004 |
| | accuracy | 0.902 (0.890–0.914) | +0.024 |
| | benchmark F1 | 0.754 (0.741–0.767) | −0.009 |

The generic text loses at most 0.6 points on NCIt-DOID. On neoplasms the solved examples
make the LLM answer "none" less often. That helps on reference sources and adds false
positives on the classes the reference leaves unmapped. Anatomy follows for the appendix.

A labelled ablation without the solved examples
([results/ontology_paper/ablation_no_demos/results.md](results/ontology_paper/ablation_no_demos/results.md))
separates the two changes:
- **The examples.** On neoplasms they account for the whole difference: accuracy +0.026,
  benchmark F1 −0.008, F1 on reference sources +0.015. On NCIt-DOID they change nothing.
- **The text and "ignore" line.** Replacing the hand-written text costs at most 0.6
  points on either task.

**Anatomy with the frozen settings** (the appendix run,
[results/ontology_paper/step5_anatomy.md](results/ontology_paper/step5_anatomy.md)):
- **Scores:** test F1 0.937 (0.926–0.947) and whole-reference F1 0.931, against 0.948 and
  0.946 for the hand-written run.
- **Why it drops:** without the vertebra and spelling rules, the label-variant anchor tier
  fails its gate, and Phase 1 loses 3 points. BioLORD adds 1 point in Phase 2. With the
  placeholder text and solved examples, the LLM answers "none" more often (22.6% against
  13.4% of close calls with a reference target).
- **Against published systems:** 0.931 is below Matcha (0.941) and above MILA (0.922), with
  the highest precision (0.982).
- **The examples' share** (the labelled no-examples ablation, section "Anatomy" of
  `ablation_no_demos/results.md`):
  - without the examples, whole-reference F1 is 0.938, so the examples cost 0.007
    (0.001–0.012), about half of the drop;
  - unlike on neoplasms, on Anatomy they make the LLM answer "none" more often.

**Error analysis of the frozen runs** ([results/ontology_paper/step4_errors.md](results/ontology_paper/step4_errors.md)):
- **Where the test misses come from:**

  | Cause | NCIt-DOID: share of misses | Neoplasms: share of misses |
  |---|---:|---:|
  | The LLM (mostly "none" with a reference target shown) | 58% | 32% |
  | Several reference targets per class; kgmatch predicts one | 14% | 58% |
  | Before the LLM (no candidate, rejected, anchors) | 18% | 10% |
  | The 1:1 step | 10% | – |

- **Almost all false positives (89% and 92%) are predictions for classes the reference
  leaves unmapped.** In seeded samples of 30, one reader (Claude) judged 18 of them on
  neoplasms and 24 on NCIt-DOID to be real equivalences.
  - On that basis neoplasms precision is about 0.89 (0.86–0.93), not the measured 0.76.
  - The full pipeline is 0.976 precise on the classes the reference maps.
  - These verdicts need checking by a person.
- **21 of 30 sampled "none" answers are over-strict.** The LLM refuses a target that
  carries the source's name as a synonym but adds a qualifier the term implies ("Fibrous
  hamartoma" against "Fibrous Hamartoma of Infancy").

On Anatomy and NCIt-DOID each phase improves on the one before. On neoplasms
it does not:
- Phase 3 gives the best accuracy and recall but the lowest F1.
- The reference maps only a third of the SNOMED classes. Most of the LLM's
  extra matches are for classes without a mapping and count as false
  positives, although a hand check of 40 suggests about two-thirds are real
  equivalences.
- Phase 2 ranks better (Hits@1 90.0% → 93.2%), but as a cut-off its fused score
  is worse than Phase 1's lexical score, on validation as well as test.

### NCIt → DOID (4,790 source classes, 3,298 reference pairs)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only (anchors + n-gram top-1) | 0.950 | 0.834 | 0.888 | 0.848 |
| Phase 1 + 2 (anchors + fused top-1) | 0.951 | 0.860 | 0.903 | 0.874 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 0.963 | 0.893 | 0.927 | 0.908 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | **0.964** | **0.895** | **0.928** | **0.910** |

The reference pairs are the `reference.rdf` test mappings of the test sources,
plus the training mappings of the 17 sources listed in both files. Over all
6,835 source classes the full pipeline scores P 0.966, R 0.898, F1 0.931.

- **Phase 1**: exact labels (767 validation matches, 99.0% right) and regex
  label variants (76, 100%) are switched on and anchor 1,992 test sources
  (1,822 + 170). The synonym tiers stay off (88% on validation). With NCIt's
  `P90` synonyms indexed, the n-gram top 20 holds the gold target for 98.6% of
  reference sources and ranks it first for 92.3% (label-only n-grams in
  `kgcandgen`: 92.7% and 78.4%).
- **Phase 2** (BioLORD, chosen on validation) lifts Hits@1 to 94.5% (MRR
  0.945 → 0.963), with the gold target in the top-5 shortlist for 98.3%.
  Recall gains 2.6 points. The step is smaller than on Anatomy because
  synonyms already make Phase 1 strong.
- **Phase 3** handles 1,990 of 4,790 test sources (42%). On those close calls
  it decides 85.5% correctly, against 78.4% for the Phase 1+2 threshold: it
  answered "none" 860 times and picked a lower-ranked candidate 48 times.
  Precision rises 0.951 → 0.964 and recall 0.860 → 0.895.
- **1:1 tiebreak**: 134 targets were claimed by more than one test source.
  62 of them were claimed by an anchor, which keeps them; the LLM settled the
  other 72. It picked a claimant other than the most confident one 14 times,
  and rejected every claimant 3 times. Over the test claimants of those 72
  targets, the greedy filter keeps 28 right and 24 wrong pairs, the LLM 34 right
  and 19 wrong. A typical fix: "Malignant Lip Neoplasm" rather than "Lip
  Carcinoma" for DOID's "lip cancer". F1 gains 0.002.

**Remaining errors**: 109 false positives (71 from the LLM, 37 from anchors, 1
auto-accepted), many of them gaps in Bio-ML's reference rather than errors:
32 exact-label anchors such as "Myelomeningocele" → "myelomeningocele" and
"Aarskog Syndrome" → "Aarskog syndrome" are not in it. 280 reference sources
got no prediction:
- 63 were auto-rejected ("Thyroid Storm" → "thyroid crisis").
- 217 were close calls where the LLM said none ("Spinal Meningocele" →
  "meningocele") or its pick lost the target. Of those, 28 were correct picks
  that lost to an anchor or in the tiebreak, against 34 lost under the greedy
  filter.

Cost on an M4 Pro: loading and Phases 1-2 take under a minute once BioLORD
embeddings are cached. Phase 3 made 2,842 close-call calls (validation and
test) to `gemma4:26b`, 55 minutes uncached, plus 76 tiebreak calls (about a
minute).

### Anatomy (2,190 source classes, 1,204 reference pairs)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| Phase 1 only (anchors + n-gram top-1) | 0.982 | 0.753 | 0.852 | 0.760 |
| Phase 1 + 2 (anchors + fused top-1) | 0.968 | 0.860 | 0.911 | 0.868 |
| Phase 1 + 2 + 3, greedy 1:1 filter | 0.979 | 0.915 | 0.946 | 0.923 |
| **Phase 1 + 2 + 3, LLM tiebreak on 1:1 conflicts** | **0.980** | **0.917** | **0.948** | **0.925** |

Accuracy is the share of reference source classes whose single predicted target
is correct. Over all 2,737 source classes (validation included) the full
pipeline scores P 0.981, R 0.914, F1 0.946.

- **Phase 1**: exact labels (184 of 184 right on validation) and regex label
  variants (19 of 19) are switched on, and anchor 813 test sources; the
  synonym tiers stay off, since Anatomy has only "related" synonyms. The gold
  target is in the n-gram top 20 for 98.0% of reference sources (label-only
  n-grams in `kgcandgen`: 95.8%) and first for 86.2%.
- **Phase 2** (bge-large) lifts Hits@1 to 92.5% (MRR 0.901 → 0.947), and the
  gold target stays in the top-5 shortlist for 97.4%. Recall gains 11 points.
- **Phase 3** handles 881 of 2,190 test sources (40%). On those close calls it
  decides 91.6% correctly, against 82.7% for the Phase 1+2 threshold, mostly
  by answering "none" for mouse classes with no human equivalent (528 times).
  Recall rises 5.7 points and precision returns to 0.98.
- **1:1 tiebreak**: of 40 targets claimed by more than one test source, 29
  were claimed by an anchor and 11 were settled by the LLM. On those 11, the
  test pairs go from 7 right and 3 wrong (greedy filter) to 9 right and 1
  wrong. For example, "adenohypophysis" now beats the higher-scoring "pars
  anterior" for "Anterior Lobe of the Pituitary Gland".

**Remaining errors**: 22 false positives, 19 of them from the LLM, mostly
near-misses the reference leaves out ("back muscle" → "Dorsal Muscle of the
Back"). 85 reference sources got no prediction:
- 30 were auto-rejected as low-scoring ("hemolymphoid system" → "Hematopoietic
  and Lymphatic System").
- 55 were close calls where the LLM said none ("hand digit" → "Finger") or its
  pick lost the target. Five of those were correct picks that lost to an
  anchor or in the tiebreak, against seven under the greedy filter.

### SNOMED CT → NCIt neoplasms (8,128 source classes, 2,819 reference pairs)

| Matcher | Precision | Recall | F1 | Accuracy |
|---|---:|---:|---:|---:|
| **Phase 1 only (anchors + n-gram top-1)** | 0.888 | 0.759 | **0.818** | 0.860 |
| Phase 1 + 2 (anchors + fused top-1) | **0.904** | 0.729 | 0.807 | 0.826 |
| Phase 1 + 2 + 3 (LLM on close calls) | 0.791 | **0.775** | 0.783 | **0.879** |

Only 2,488 of the 8,128 test classes (31%) have a reference mapping. The
reference is also many-to-one: 38% of test pairs share their NCIt class with
another SNOMED class. Over all 11,271 source classes the full pipeline scores
P 0.794, R 0.806, F1 0.800.

- **1:1 filter off.** The tuning step compares the validation F1 of the no-LLM
  matcher with and without the 1:1 filter: 0.792 with it, 0.871 without. The
  filter is switched off, so no tiebreak runs. Anatomy (0.909 vs 0.873) and
  NCIt-DOID (0.915 vs 0.893) keep it.
- **Phase 1**: exact labels (296 validation matches, 97.6% right) and regex
  label variants (154, 100%) are switched on and anchor 1,111 test sources. The
  synonym tiers stay off (87% and 84%). The n-gram top 20 holds the gold
  target for 98.8% of reference sources and ranks it first for 90.0%.
- **Phase 2** (BioLORD, chosen on validation: Hits@1 0.950 vs 0.918 for
  bge-large) lifts Hits@1 to 93.2% (MRR 0.934 → 0.953), with the gold target in
  the top-5 shortlist for 98.1%. Thresholded on its own it loses recall
  (0.759 → 0.729): non-matching tumour classes have high dense similarity.
- **Phase 3** handles 3,180 test sources (39%), 2,003 of them with no
  reference mapping. It decides 76.4% of close calls correctly, against 83.6%
  for the Phase 1+2 threshold, which abstains on most of them. Recall rises to
  0.775 and accuracy to 0.879, while precision falls to 0.791.

**Remaining errors**: 579 false positives:
- **507 are LLM matches for SNOMED classes with no reference mapping.** In a
  hand check of 40 such validation matches, about 27 are equivalent ("Desmoplastic
  malignant melanoma" → "Desmoplastic Melanoma", "Malignant lipomatous tumor" →
  "Liposarcoma"). About 13 are broader or narrower picks ("Capillary
  lymphangioma" → "Lymphangioma", "Primary malignant neoplasm of lip" →
  "Malignant Lip Neoplasm").
- **The other 72 name a wrong target for a mapped class.** Some of them follow
  the reference's looseness instead: "Solitary plasmacytoma of bone" is mapped
  to "Plasmacytoma", not to the identically named NCIt class.

245 reference sources got no prediction: 41 were auto-rejected and 204 were
close calls where the LLM said none. Neither the LLM nor the reference is
strict: "Adenomatous polyp of cervix uteri" is mapped to "Cervical Polyp".

Two changes tried on validation did not help:
- A prompt with two oncology rules ("primary" is narrower; carcinoma is a
  narrower kind of malignant neoplasm) scored 232 against 234 of 300 validation
  close calls.
- A minimum fused score for accepting the LLM's pick, tuned on validation,
  raises validation F1 at most to 0.874. That is still below the Phase 1
  baseline's 0.879.

Cost: 4,426 close-call calls (validation and test) to `gemma4:26b`, about
1 h 37 min uncached.

## Comparison with published results

Our alignments were re-scored the way each benchmark scores them (checked
November 2026). Rows other than kgmatch are copied from the official OAEI
result pages or from the papers.

**Anatomy** (OAEI Anatomy, whole reference of 1,516 pairs):

| System | Edition | Precision | Recall | F1 | Recall+ |
|---|---|---:|---:|---:|---:|
| **kgmatch, all 2,737 source classes** | — | **0.981** | 0.914 | **0.946** | 0.774 |
| kgmatch, frozen generic settings (paper appendix) | — | 0.982 | 0.885 | 0.931 | 0.700 |
| kgmatch, test split only (80%) | — | 0.980 | 0.917 | 0.948 | — |
| kgmatch, ref. sources only | — | 0.996 | 0.914 | 0.953 | — |
| Matcha (best in each year, 2022-2025) | 2025 | 0.951 | **0.931** | 0.941 | **0.82** |
| MILA, Llama-3.1-70B (paper) | 2024 data | 0.974 | 0.875 | 0.922 | — |
| Agent-OM (LLM agent) | 2025 | 0.959 | 0.883 | 0.920 | 0.698 |
| ALIN | 2025 | 0.942 | 0.884 | 0.912 | 0.70 |
| LogMapLLM | 2025 | 0.964 | 0.842 | 0.899 | 0.588 |
| LogMapBio | 2025 | 0.885 | 0.911 | 0.898 | 0.766 |
| LogMap | 2025 | 0.917 | 0.848 | 0.881 | 0.602 |
| StringEquiv baseline | — | 0.997 | 0.622 | 0.766 | 0 |

kgmatch matches the best published F1 with higher precision, while Matcha
has higher recall: it finds more of the matches that a plain string comparison
misses (recall+ 0.82 vs 0.77). kgmatch's recall+ is measured against our own
re-implementation of StringEquiv, which finds 939 pairs at P 0.997, R 0.617;
the official one finds 946 pairs at P 0.997, R 0.622. The comparison is not
like-for-like: Anatomy is an unsupervised track, so OAEI systems never see the
reference. kgmatch used the reference for 20% of the source classes, to tune
its thresholds, gate its anchors and revise its prompt once, and the
whole-reference row includes those classes.

**Two Bio-ML protocols.** The Bio-ML tables score every predicted pair. MILA
matches only the source classes that appear in the reference, which removes
every false positive on unmatched classes. Its released code
([mariatab/MILA](https://github.com/mariatab/MILA), commit 3571aac, read
2026-12-06) takes the entities to match from the reference file:
`rip_pipeline.py` gets `source_entities` from `extract_reference_data()`
("Extraction of source entities to be matched"), `config.yaml` sets the test
`input_file` to `reference`, and `extract_and_save_entities_from_rdf()`
returns "the list of the first entities in the pairs". The paper's runtime
tables also count "entities in reference dataset" per task (3,804 for
neoplasms, the size of the full reference). kgmatch is reported both ways.
*Ref. sources only* keeps the predictions whose source class is in the test
reference.

**NCIt → DOID** (Bio-ML, semi-supervised setting: the 70% test mappings
are scored, and the 30% training mappings count as neither right nor wrong):

| System | Edition | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| **kgmatch** | 2022 | 0.952 | 0.898 | **0.924** |
| kgmatch, ref. sources only | 2022 | 0.996 | 0.898 | 0.944 |
| kgmatch, frozen generic settings (paper) | 2022 | 0.951 | 0.891 | 0.920 |
| kgmatch, frozen generic, ref. sources only | 2022 | 0.996 | 0.891 | 0.941 |
| kgmatch, frozen generic settings (paper) | 2024 | 0.952 | 0.892 | 0.921 |
| kgmatch, frozen generic, ref. sources only | 2024 | 0.996 | 0.892 | 0.941 |
| Matcha-DL (best in 2022) | 2022 | 0.955 | 0.801 | 0.871 |
| BERTMap | 2022 | 0.823 | 0.887 | 0.854 |
| AMD | 2022 | 0.858 | 0.770 | 0.811 |
| LogMap | 2022 | 0.896 | 0.661 | 0.761 |
| BioGITOM (best in 2024) | 2024 | 0.944 | 0.884 | 0.913 |
| HybridOM | 2024 | 0.895 | 0.913 | 0.904 |
| LogMapBio | 2024 | 0.811 | 0.959 | 0.879 |
| MILA, Llama-3.1-70B (paper) | 2024 data | 0.967 | 0.928 | 0.947 |

The MILA paper prints an F1 of 0.970, but its own P and R give 0.947. In the
unsupervised setting of the 2024 data (whole reference scored, no training
mappings), the best published F1s are MILA 0.948, HybridOM 0.918,
SORBETMatcher 0.913, LogMapBio 0.908 and GenOM 0.901.

How to read this table:
- **Checked against the official evaluator.** kgmatch's Bio-ML scorer was compared with
  DeepOnto 0.9.3's `matching_eval` on all six 2022 runs, and every count agrees
  ([results/ontology_paper/deeponto_check/results.md](results/ontology_paper/deeponto_check/results.md)).
  The 2024 files also mark the classes added in 2023 as `use_in_alignment = false`, which
  the official evaluation ignores. Since 2026-12-01 the pipeline leaves those classes out
  as sources and candidate targets, and keeps them only as superclass context. So its
  predictions never involve them. Earlier files mark no class, so their runs are
  unchanged.
- **Why 0.924, not 0.928.** The official formula also counts as false
  positives kgmatch's predictions for validation sources that are not training
  mappings. That is why this row is lower than the test-split F1 of 0.928
  reported above.
- **Editions.** The 2023-2024 editions rebuilt the ontologies but kept the
  same 4,686 reference pairs. Systems run on both editions score within 0.01
  (LogMap 0.761 vs 0.767, BERTMap 0.854 vs 0.856), so comparing across
  editions is indicative only.
- **Model size.** MILA uses a 70B LLM; kgmatch uses a local 26B one.
- **Ranking metrics.** Bio-ML's MRR / Hits@1 rank 100 given candidates per
  mapping, whereas kgmatch ranks against the whole target ontology, so those
  metrics are not comparable.

In short, kgmatch scores above every official OAEI Bio-ML entry on NCIt-DOID
(2022 and 2024), with the hand-written text and with the frozen generic settings (0.920 on
2022, 0.921 on the 2024 edition).
It is below MILA's paper result, and level with it when only reference sources are scored
(0.944 hand-written and 0.941 generic, against 0.947).

**SNOMED CT → NCIt neoplasms** (Bio-ML, semi-supervised setting):

| System | Edition | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| **kgmatch, Phase 1 only** | 2022 | 0.853 | 0.781 | **0.815** |
| kgmatch, Phase 1 + 2 + 3 | 2022 | 0.728 | 0.801 | 0.763 |
| kgmatch, Phase 1 + 2 + 3, ref. sources only | 2022 | 0.974 | 0.801 | 0.879 |
| kgmatch, frozen generic settings (paper) | 2022 | 0.696 | 0.824 | 0.754 |
| kgmatch, frozen generic, ref. sources only | 2022 | 0.976 | 0.824 | 0.893 |
| kgmatch, frozen generic settings (paper) | 2024 | 0.670 | 0.822 | 0.738 |
| kgmatch, frozen generic, ref. sources only | 2024 | 0.975 | 0.822 | 0.892 |
| Matcha-DL (best in 2022) | 2022 | 0.956 | 0.615 | 0.748 |
| BERTMap-Lite | 2022 | 0.775 | 0.713 | 0.743 |
| BERTMap | 2022 | 0.575 | 0.784 | 0.664 |
| LogMap | 2022 | 0.783 | 0.547 | 0.644 |
| Matcha-DL (2023-24, from the MILA paper) | 2024 data | 0.806 | 0.714 | 0.757 |
| HybridOM (best in 2024) | 2024 | 0.747 | 0.718 | 0.732 |
| LogMapBio | 2024 | 0.675 | 0.793 | 0.729 |
| MILA, Llama-3.1-70B (paper) | 2024 data | 0.926 | 0.863 | 0.893 |

**How kgmatch compares:**
- **Hand-written runs:** every variant beats the official entries.
- **Frozen generic run (0.754):** level with Matcha-DL (0.748), inside its 95% interval
  (0.741–0.767).
- **Best kgmatch result under the benchmark protocol:** Phase 1 alone.
- **Reference sources only:** the hand-written full pipeline is 0.014 behind MILA, and the
  frozen generic run equals MILA (0.893).
- **On the 2024 edition (0.738, interval 0.726–0.750):** level with the best official entry,
  HybridOM, and with LogMapBio; below Matcha-DL's 2023–24 figure from the MILA paper (0.757). The 2024 SNOMED labels carry the semantic tag,
  so no anchor tier passes its gate and more unmapped classes reach the LLM
  ([results/ontology_paper/bioml2024_results.md](results/ontology_paper/bioml2024_results.md)).
- **How the paper reports it:** as a finding about partial references
  ([results/ontology_paper/neoplasms_reporting.md](results/ontology_paper/neoplasms_reporting.md)).
  - Only 31% of the SNOMED classes have a mapping.
  - 889 of the frozen run's 960 benchmark false positives are predictions for classes with
    none, and most of a sample of those looks right.
  - Under the benchmark, Phase 1 alone ranks ahead of the full pipeline. On reference
    sources only, it ranks behind.

In the unsupervised setting, the best published F1s on the 2024 data are MILA 0.903, GenOM
0.774 and LogMapBio 0.771.

**The other three Bio-ML equivalence tasks** (2024 edition, semi-supervised; frozen settings,
run 2026-12-03/04; [results/ontology_paper/bioml_more_results.md](results/ontology_paper/bioml_more_results.md)).
Each cell gives P / R / F1; kgmatch's F1 has a 95% interval.

| Task | kgmatch | kgmatch, ref. sources only | Best official 2024 entry | Matcha-DL (MILA paper) | MILA (paper) |
|---|---|---|---|---|---|
| OMIM → ORDO | 0.878 / 0.681 / **0.767** (0.753–0.781) | 0.975 / 0.681 / 0.802 | BioGITOM 0.951 / 0.773 / 0.853 | 0.745 / 0.732 / 0.738 | 0.874 / 0.784 / 0.827 |
| SNOMED → NCIt pharm | 0.731 / 0.691 / **0.711** (0.699–0.722) | 0.998 / 0.691 / 0.816 | HybridOM 0.884 / 0.886 / 0.885 | 0.903 / 0.872 / 0.888 | 0.979 / 0.764 / 0.858 |
| SNOMED → FMA body | 0.395 / 0.821 / **0.533** (0.524–0.542) | 0.989 / 0.821 / 0.897 | BioGITOM 0.962 / 0.886 / 0.923 | 0.959 / 0.825 / 0.887 | 0.967 / 0.815 / 0.884 |

- **OMIM → ORDO:** second among the nine official 2024 entries, behind BioGITOM. No anchor
  tier passes its gate, so 83% of the sources reach the LLM. The LLM lifts F1 from 0.599
  (Phase 1) to 0.767.
- **pharm:** below every official entry. The LLM answers "none" on 73% of the close calls
  that have a reference target. Nearly all of these are "Product containing X" against NCIt's
  "X", which the reference counts as equivalent.
- **body:** eighth of nine. Precision falls to 0.395: the LLM also maps SNOMED's "Entire X"
  classes, while the reference maps mostly their "Structure of X" twins. Phase 1 alone scores
  0.846.
- **Scorer check:** DeepOnto agrees exactly on all three runs.

Sources:
- [OAEI Anatomy 2025](https://oaei.ontologymatching.org/2025/results/anatomy/index.html)
- [OAEI Anatomy 2024](https://oaei.ontologymatching.org/2024/results/anatomy/index.html)
- [Bio-ML 2022 NCIt-DOID](https://krr-oxford.github.io/OAEI-Bio-ML/2022/results/equiv_match/NCIT2DOID.equiv.html)
- [Bio-ML 2024 NCIt-DOID](https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/equiv_match/NCIT-DOID.html)
- [Bio-ML 2022 neoplasms](https://krr-oxford.github.io/OAEI-Bio-ML/2022/results/equiv_match/SNOMED2NCIT-Neoplas.equiv.html)
- [Bio-ML 2024 neoplasms](https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/equiv_match/SNOMED-NCIT_Neoplas.html)
- Bio-ML 2024 [OMIM-ORDO](https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/equiv_match/OMIM-ORDO.html),
  [pharm](https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/equiv_match/SNOMED-NCIT_Pharm.html),
  [body](https://krr-oxford.github.io/OAEI-Bio-ML/2024/results/equiv_match/SNOMED-FMA_Body.html)
- [MILA](https://arxiv.org/abs/2501.11441)
- [GenOM](https://arxiv.org/abs/2508.10703)

## How a source class is decided

```
                ┌──────────────────────────── Phase 1 ───────────────────────────┐
source class ──►│ anchored by an enabled tier? ──yes──► accept (anchor)          │
                │        no                                                      │
                │ char n-gram top-20 (labels + synonyms)                         │
                └────────┬───────────────────────────────────────────────────────┘
                ┌────────▼──────────────────── Phase 2 ──────────────────────────┐
                │ dense cosine, fused = w·lex + (1−w)·dense, keep top-5          │
                │ fused ≥ accept and top1 − top2 ≥ margin ──► accept top-1       │
                │ fused < reject                          ──► no match           │
                │ otherwise (close call)                  ──► Phase 3            │
                └────────┬───────────────────────────────────────────────────────┘
                ┌────────▼──────────────────── Phase 3 ──────────────────────────┐
                │ LLM picks one of the 5 candidates, or none                     │
                │ target claimed by several sources (when the 1:1 filter is on): │
                │   an anchor among them ──► the anchor keeps it                 │
                │   otherwise           ──► LLM picks one claimant, or none      │
                └────────┬───────────────────────────────────────────────────────┘
                         ▼
                   alignment.rdf
```

A *close call* is a source whose best Phase 2 score is either too near the
runner-up (margin below the tuned `margin`) or too near the decision boundary
(between `reject` and `accept`). Everything clear-cut is decided without the LLM.

The *tiebreak* reverses the question: it shows the LLM the contested target and
every source class that claims it, listed from most to least confident, and asks
which one, if any, is its exact equivalent. Anchors are not second-guessed:
on validation, letting the LLM judge targets that an anchor claimed never
removed a wrong anchor and overturned up to two correct ones. Whether the
filter applies at all is tuned per dataset (see below); on neoplasms it is off.

### Anchor tiers

| Tier | Rule |
|---|---|
| exact label | normalised labels equal; the target is the only one with that label |
| label variant | labels equal after dropping stopwords and possessives, singularising, roman→arabic numerals and sorting tokens. With `--string-rules curated` (the first runs) also UK→US spelling (28 hand-collected words), "nos" as a stopword, and "cervical vertebra 4" → "C4 vertebra"; unique on both sides |
| exact synonym | a label or *exact* synonym equal (oboInOwl `hasExactSynonym`, SKOS labels, NCIt `P90`/`P108`, FMA `synonym`); unique on both sides |
| synonym variant | the same after the variant rules; unique on both sides |

A tier is switched on when its validation precision reaches `--anchor-precision`
(0.97) with at least 10 validation matches, judged in order on what the enabled
earlier tiers leave. No rule is safe everywhere. Measured over the whole
reference of each dataset, regex label variants are 98-100% precise on
Anatomy, NCIt-DOID and SNOMED-NCIt neoplasms but 21-35% on SNOMED-FMA body and
SNOMED-NCIt pharmacology, while synonym matches are 98% precise on the SNOMED
pairs but 80% on Anatomy (its synonyms are "related" ones) and 88% on the
NCIt-DOID validation split. Edit-distance anchors (within 8%
of the string length) were 10-77% precise on every dataset, so there is no
such tier: one character often matters (C4/C5, type 1/type 2, drug salts). The
0.97 default comes from that cross-dataset analysis, where precise and
imprecise tiers fell either side of it.

## Evaluation protocol

- **Splits.** With `--validation-reference` (the Bio-ML presets pass
  Bio-ML's `input.rdf`), the validation split is the sources of that training
  reference plus the same share (30%) of the unmatched sources, and the test
  split is the rest, scored against `reference.rdf`. Without it (`anatomy`),
  source classes are split 20 / 80 with a fixed seed (13).
- **Tuning.** Every free setting is chosen on validation, from Phase 1-2
  scores only:
  - which anchor tiers to use
  - the encoder (`ncit-doid`: BioLORD 0.944 vs bge-large 0.938 validation
    Hits@1; `neoplas`: 0.950 vs 0.918; `anatomy`: 0.950 vs 0.927, checked in step 2;
    the first Anatomy runs used bge-large)
  - the fusion weight (best Hits@1)
  - the auto-accept region (largest coverage at ≥ 0.99 precision)
  - the auto-reject cut (loses ≤ 1% of recoverable sources)
  - the thresholds of the no-LLM baselines (best F1)
  - whether to enforce 1:1 (the validation F1 of the no-LLM matcher with and
    without the greedy filter)
- **Prompt.** The Anatomy prompt was revised once after a pilot on validation
  close calls. For `ncit-doid` the same prompt is used with the domain and its
  qualifier examples swapped in; a second variant with two extra rules was
  tried on 300 validation close calls, scored 252 against 251, and was not
  adopted. The tiebreak was piloted on the 81 conflicts that have a validation
  claimant, scoring validation claimants only:
  - Letting anchors keep their targets was better than letting the LLM judge them.
  - Dropping every claimant when the LLM says "none" was better than falling back to the greedy pick.
  - Listing claimants by confidence or by URI made no real difference (F1 0.65 either way); confidence order is kept.
  - For `ncit-doid`, one tiebreak rule ("cancer means any malignant neoplasm;
    carcinoma … are narrower kinds of cancer") took the LLM-judged validation
    pairs from 14 right and 7 wrong to 15 and 5. The greedy filter gets 13 and 11.

  The LLM never sees gold data.
- **Prompt text (2026-11-30).** The hand-written per-dataset text above is now
  `--prompt-text curated`, kept for ablation; it rebuilds the stored runs byte for byte. The
  hand-written string rules are `--string-rules curated`. The generic options are:

  | `--prompt-text` | Ontology names | Domain in the system prompt |
  |---|---|---|
  | `placeholder` (default) | "the source ontology" / "the target ontology" | none |
  | `names` | read from the class IRIs (`MA`, `NCI`, `Thesaurus`, `DOID`, `snomed`) | none |
  | `generic` | the LLM's name and description of each ontology, from 40 sampled classes (`ontology_profiles.json`) | the LLM's topic |

  All three also use:
  - one fixed list of qualifier examples, the same for every dataset;
  - no tiebreak rules;
  - a system prompt without the word "biomedical".

- **Choices made on validation (step 2, 2026-11-30).** The rules were committed before any
  answer was seen (`results/ontology_step2/step2_rules.md`). Each variant answered the
  same validation close calls whose source has a reference target: 492 on NCIt-DOID and
  425 on neoplasms, which decided, and 113 on Anatomy, a check only. Pooled accuracy:

  | Choice | Options (pooled accuracy) | Chosen |
  |---|---|---|
  | `--prompt-text` | placeholder 0.850, names 0.859, generic 0.854; curated 0.853 for reference | `placeholder`: within 1 point of the best |
  | `--ignore-rule` | `fixed` 0.850 (species, spelling, word order, abbreviation, Latin vs English), `neutral` 0.851 (spelling, word order, abbreviation) | `neutral` |
  | `--demos` | none 0.851, `own` 0.862 (three of the task's own validation close calls) | `own`: more than 1 point better |

  The hand-written text was no better than the placeholder. The examples' gain is split:
  - neoplasms gains 5.0 points;
  - NCIt-DOID loses 2.2;
  - the Anatomy check loses 5.3.

  It comes mostly from fewer "none" answers, which these questions cannot penalise (see
  `results/ontology_step2/step2_results.md`).
- **Baselines** share the anchors and resolve 1:1 conflicts with the greedy
  filter (most confident claimant wins) when the filter is on, so the Phase 3
  rows are compared with the strongest matchers that use no LLM.
- **Benchmark scoring.** Each `report.md` also scores the final alignment the
  way the benchmark does: every predicted pair, with Bio-ML training mappings
  ignored. It repeats the score with predictions restricted to reference
  sources.
- **Bio-ML caveat.** Its references come from curated cross-references and
  are incomplete, so some "false positives" are true matches (the pilot found
  e.g. "Abducens Nerve Disorder" → "abducens nerve disease"): precision is a
  lower bound.

## OAEI Knowledge Graph track (v4)

`python -m kgmatch.kgtrack` matches the five DBkWik wiki pairs of the KG track: wiki
pages (instances), classes and properties. The pairs are read from the track's reference
files, and each file's name gives the two wiki dumps it joins. Pages are queried from the
wiki with fewer pages. The reference's direction is read from which wiki its first
entities belong to. Nothing is set per dataset:

| Reference | Query wiki → target wiki | Query pages | Reference pairs (pages / classes / properties) |
|---|---|---:|---|
| `marvelcinematicuniverse-marvel` | marvelcinematicuniverse → marvel | 17,187 | 1,653 / 2 / 11 |
| `memoryalpha-memorybeta` | memoryalpha → memorybeta | 45,828 | 9,295 / 14 / 55 |
| `memoryalpha-stexpanded` | stexpanded → memoryalpha | 13,426 | 1,725 / 13 / 41 |
| `starwars-swg` | swg → starwars | 9,634 | 1,096 / 5 / 20 |
| `starwars-swtor` | swtor → starwars | 4,180 | 1,358 / 15 / 56 |

### How a wiki page is decided

1. **Phase 1.** Character n-gram candidates (top 20), and anchors from exact labels and
   label variants.
2. **Phase 2.** Dense cosine on the page text (label, other names, types and the first 200
   characters of the abstract, `bge-large-en-v1.5`), fused with the lexical score.
3. **Link-based candidates.** Target pages that link to the images of the source page's
   anchored neighbours, weighted by idf. Hub pages with over 1,000 in-links are ignored.
4. **Pair scorer.** A gradient-boosted classifier scores every (page, candidate) pair. Its
   features are the lexical, dense and fused scores, name and label identities, neighbour
   overlap through the anchors, type compatibility through a class map learned from the
   anchors, qualifier flags, mentions in the abstract, and both retrievers' ranks.
5. **Router.** A second classifier judges the top candidate from the pair probabilities
   (top two, margin, mutual best, list length). It auto-accepts at 97% validation precision
   (99% in the first full run; 97% was better on validation pages, since the LLM is right
   on only 75–88% of reference questions).
6. **Reject budget.** A page is rejected without an LLM call when the probability mass of
   its top 5 is below the cut that loses at most 2% of the pair's recoverable validation
   reference pages (anchored, or the reference target in the Phase 2 top 5).
7. **Phase 3.** Everything else goes to the LLM with its top 5, excluding targets that an
   auto-accept already takes.
8. **Anchor check.** An anchor goes to the LLM, together with its "label (qualifier)"
   siblings, when its target has such siblings or its abstract says it "may refer to"
   several things. The LLM can re-point it; when it answers "none", the anchor stays.
   Re-pointing is applied to a pair only when it fixes more of that pair's validation
   anchors than it breaks.
9. **1:1.** The final alignment is greedy one-to-one: anchors first, then auto-accepts,
   then LLM picks.

The pair scorer and the router are trained once, on the validation splits of all five
pairs together ("pooled"). Validation pages are scored out of fold; test pages by the
models fitted on validation only. Each pair's split holds out one in five reference pages
and one in five of the other pages (seed 13).

`--train-on` sets where everything learned comes from. That covers the scorer, the router,
the fusion weight, both thresholds, the solved examples and the decision to re-point
anchors.

| Setting | Learns from | Labels of the pair being matched |
|---|---|---|
| `split` (default) | every pair's validation split (20% of its reference), pooled | its validation split |
| `other-pairs` | the full references of the four other pairs | none |
| `unrelated-pairs` | the full references of the pairs that share no wiki with it | none |

In the two held-out settings, nothing comes from the pair's own labels:
- **Fusion weight:** the one with the best Hits@1 over the training pairs' references.
- **Scorer and router:** trained on the training pairs' references.
- **Thresholds** (`--held-out-thresholds`):
  - **`label-free`** (default) sets them from the pair's own scores. Auto-accept takes the
    largest group of top-scoring pages whose mean router score is at least 97%. The reject
    cut loses at most 2% of the expected matches; a page's expected matches are its top-5
    probability mass, capped at 1, and the total counts every open page plus every anchor.
  - **`training-pairs`** takes 97% precision and the 2% recoverable-page cut from the
    training pairs, as absolute scores.

  Each pair's scores sit on a different scale, so the absolute cuts fit some pairs badly.
  On validation pages the label-free thresholds raise the best possible F1 from 0.921 to
  0.936, at about twice the LLM calls (step 4, `results/kgtrack_generic/step4_results.md`).
- **Solved examples:** none by default, as chosen on validation. With `--demos
  other-pairs` they come from the training pairs' reference pages, each shown with its own
  wiki's names and page texts.
- **Anchor re-pointing:** applied when, over their reference anchors, it fixes more than
  it breaks. Each pair's anchor checks are answered with its own prompt.

A test checks that changing a held-out pair's reference leaves its routing untouched.
Scores are still reported on the test split (80%) and on all reference pages. The test
split leaves out the 20% that steered choices made across all pairs, such as the prompt.
`unrelated-pairs` also keeps out what two pairs share through a common wiki: the Star Trek
pairs share Memory Alpha, the Star Wars pairs share Wookieepedia.

Classes and properties have too few reference pairs to tune anything. A unique exact
label is accepted as it is. Every other class and property with a lexical candidate goes
to the LLM with its top 5 (1,384 questions in the full run).

The instance prompt is the one measured on 300 memoryalpha → memorybeta close calls
(0.900 accuracy, 1.07 s per question, 4 parallel requests on an M4 Pro). The rules come
first, then three solved examples, then one question, and the answer is a bare
`{"choice": n}` constrained by a JSON schema. The solved examples come from the pair's
validation reference pages, routed pages and anchor checks alike. One of them shows a
match whose two titles share no word, when the pair has one.

The prompt text is the same for every pair except for the two wikis' names
(`--prompt-text`). The look-alike examples ("a work and its adaptation, a person and their
family, …") and the qualifier example ("Mercury (planet)") are fixed.

- **`names`** (default). Only the names in the wikis' addresses (`memory-alpha.wikia.com`
  → "Memory Alpha"), with no description and no topic.
- **`generic`**. The LLM describes each wiki from 40 pages picked at random (seed 0):
  title, infobox types and the start of the text. It gives a name, a description of at
  most 10 words and a topic. The topic is used as in "two Star Trek wikis" and "an expert
  in Star Trek". The descriptions are saved to `wiki_profiles.json` in the output folder.
- **`curated`**. The hand-written per-dataset text of the first full run, kept in
  `kgmatch/kg_curated.py` for comparison only:
  - a description of each wiki;
  - the franchise of each pair;
  - look-alike examples per franchise;
  - "Bound (episode)" as the qualifier example;
  - one rule on how the Marvel Database names TV episodes.

  It rebuilds that run's 13,572 prompts byte for byte, so their cached answers are reused.

These settings were chosen on validation questions only, by rules written down before any
answer was seen (`results/kgtrack_generic/step3_rules.md`, results in `step3_results.md`).
There were 558 validation questions in the split setting and 723 in the held-out one.

| Choice | Compared | Accuracy | Chosen |
|---|---|---|---|
| Wiki text | curated / generic / names | 0.722 / 0.731 / 0.746 | `names` |
| Solved examples (split) | 3 own examples / none | 0.746 / 0.681 | 3 own examples |
| Questions per call | 1 / 4 | 0.746 / 0.731 (and slower) | 1 |
| Solved examples (held-out) | other pairs' examples / none | 0.739 / 0.755; with the final label-free routing 0.684 / 0.689 | none |

The hand-written per-dataset text is no better than the generic text. With solved
examples, all 26 Marvel validation questions whose answer is an episode page are right
without the Marvel rule; without examples, 11 of them are.

Scoring follows the track's rule for its partial reference. A predicted pair is judged
only when its source or its target is in the reference. Instance scores are reported on
each pair's test split.

### Final runs with the frozen config (2026-11-29)

Both runs used tag `kgtrack-paper-v1` and the settings in
[configs/kgtrack_paper.json](configs/kgtrack_paper.json), started by
`scripts/run_kgtrack_paper.sh`:
- **Split:** 20% of each pair's reference labels its validation split.
- **Held-out:** no labels from the matched pair; it learns from the other four pairs.

Details, intervals and the analysis are in
[step6_results.md](results/kgtrack_generic/step6_results.md).

Wiki pages, F1 on each pair's test split:

| Pair | Split: no LLM | **Split (20% labels)** | **Held-out (no own labels)** | Held-out, anchor check off (post hoc) | DogMa | TIM |
|---|---:|---:|---:|---:|---:|---:|
| marvelcinematicuniverse-marvel | 0.745 | **0.809** | **0.616** | 0.756 | 0.80 | 0.82 |
| memoryalpha-memorybeta | 0.912 | **0.947** | **0.938** | 0.938 | 0.93 | 0.92 |
| memoryalpha-stexpanded | 0.946 | **0.969** | **0.963** | 0.963 | 0.95 | 0.95 |
| starwars-swg | 0.803 | **0.898** | **0.870** | 0.870 | 0.89 | 0.81 |
| starwars-swtor | 0.916 | **0.930** | **0.925** | 0.925 | 0.93 | 0.91 |
| Mean (95% CI) | 0.864 | **0.911** (0.905–0.917) | **0.862** (0.855–0.870) | 0.890 (0.884–0.897) | 0.90 | 0.88 |

| Run | LLM calls | LLM time | Whole alignment, all sources |
|---|---:|---:|---:|
| Split | 12,938 | 3.1 h | 0.913 |
| Held-out | 24,195 | 5.8 h | 0.866 |

- **The generic prompt text costs nothing.** With no dataset-specific text or rules, the
  split run scores 0.911, against 0.908 for the first run with hand-written text.
- **The held-out run loses 0.048,** mostly on Marvel. Its anchor-check gate counts fixes and
  breaks over the training pairs' anchors, so Marvel's many breaks decide the result:
  - **With Marvel as a training pair,** the gate stays off for the four other pairs.
  - **When Marvel is the matched pair,** the gate turns on and re-points 344 of its anchors
    (19 fixes, 188 breaks).
- **Without its own solved examples, Marvel's LLM accuracy halves** (0.59 → 0.35 of test
  reference questions).
- **The "anchor check off" column was computed after the runs** from the saved answers. It
  is not part of the frozen method.
- **Reporting decision:** the paper reports these frozen runs as they are, with the split
  run as the headline. The post-hoc figures appear only as labelled ablations.
- **Official scoring:** MELT 3.3's evaluator gives exactly these F1 scores, to six decimals,
  for every pair and kind in all three runs.
  - **Fixed bug:** `write_alignment` used to write URIs unescaped, which made the Marvel
    and memoryalpha-memorybeta files malformed XML ("&" in 7–12 page titles). It now
    escapes them (2026-11-30), and the saved files were rewritten to match.

### Error analysis of the frozen runs (2026-11-30)

Details are in [step6_errors.md](results/kgtrack_generic/step6_errors.md), and the scripts
in `results/kgtrack_generic/step6/`. Everything is computed on the test split.

- **Where the split run's misses come from:**

  | Stage | Share of misses | F1 if fixed |
  |---|---:|---:|
  | Pages that never reach the LLM (no candidate, or rejected) | 46% | +0.023 |
  | Exact-label anchors on the wrong page | 29% | +0.037 |
  | The LLM | 22% | +0.022 |

- **Recurring patterns:**
  - a plain title that is a disambiguation or homonym page ("Utah" against "Utah (State)");
  - wiki naming conventions (Marvel's "Marvel's <Series> Season N M" episodes, swg's
    "/Legends" subpages);
  - duplicate pages in the query wiki.
- **One reader (Claude) checked 90 sampled errors:** about a half to two-thirds are real. The
  rest follow a reference convention, hit a duplicate page, or have a doubtful reference
  entry. These verdicts need checking by a person.
- **The partial reference judges only about 60% of the predictions.** A sample of unjudged
  ones is 0.57–0.73 precise, against 0.95 on the judged part. This holds for every system
  scored on the track.

### First run (hand-written prompt text, 2026-11-29)

This run used the hand-written per-dataset prompt text (now `--prompt-text curated`). Its
loader also dropped Memory Alpha's 71 project pages ("Memory Alpha:…"); none of them is in
any reference.

gemma4:26b on an M4 Pro answered 13,572 questions in 3.4 hours (0.90 s each, 4 in
parallel). The whole run, preparation included, took 3 h 36 min.

Wiki pages, F1 on each pair's test split (80% of the reference pages; the other 20%
trained the scorer and router and supplied the solved examples):

| Pair | No LLM | **kgmatch** | Perfect LLM | DogMa | TIM | Label + alt-label baseline |
|---|---:|---:|---:|---:|---:|---:|
| marvelcinematicuniverse-marvel | 0.729 | **0.799** | 0.881 | 0.80 | 0.82 | 0.76 |
| memoryalpha-memorybeta | 0.898 | **0.946** | 0.956 | 0.93 | 0.92 | 0.89 |
| memoryalpha-stexpanded | 0.936 | **0.969** | 0.980 | 0.95 | 0.95 | 0.90 |
| starwars-swg | 0.791 | **0.897** | 0.933 | 0.89 | 0.81 | 0.74 |
| starwars-swtor | 0.910 | **0.929** | 0.962 | 0.93 | 0.91 | 0.91 |
| Mean | 0.853 | **0.908** | 0.942 | 0.90 | 0.88 | 0.84 |

"No LLM" keeps only anchors and auto-accepts; "Perfect LLM" assumes every LLM answer
agrees with the reference. F1 over all reference pages, validation included, differs from
the test F1 by at most 0.005.

Classes, properties and the whole alignment, over all sources (nothing here was tuned):

| Pair | Classes: kgmatch / DogMa / TIM | Properties: kgmatch / DogMa / TIM | Overall: kgmatch / DogMa / TIM | LLM questions | LLM minutes |
|---|---|---|---|---:|---:|
| marvelcinematicuniverse-marvel | **1.00** / 1.00 / 1.00 | **1.00** / 0.95 / 0.95 | **0.800** / 0.81 / 0.82 | 3,216 | 51 |
| memoryalpha-memorybeta | **0.83** / 0.53 / 0.96 | **0.95** / 0.93 / 0.97 | **0.945** / 0.93 / 0.92 | 3,785 | 52 |
| memoryalpha-stexpanded | **0.78** / 0.73 / 0.96 | **0.95** / 0.98 / 0.98 | **0.966** / 0.95 / 0.95 | 2,147 | 33 |
| starwars-swg | **1.00** / 1.00 / 0.89 | **1.00** / 1.00 / 1.00 | **0.904** / 0.89 / 0.81 | 3,521 | 55 |
| starwars-swtor | **0.97** / 0.97 / 0.93 | **0.97** / 0.96 / 0.95 | **0.933** / 0.93 / 0.92 | 903 | 12 |
| Mean | **0.92** / 0.84 / 0.95 | **0.98** / 0.96 / 0.97 | **0.910** / 0.90 / 0.88 | 13,572 | 204 |

DogMa and TIM are the two best systems of
[OAEI 2025](https://oaei.ontologymatching.org/2025/results/knowledgegraph/index.html),
scored by the track over the whole reference and rounded to two decimals there, so
differences under 0.01 are ties. kgmatch's own implementation of the track's rule gives
exactly the scores of the track's evaluator. MELT 3.3, run offline in
`results/kgtrack_generic/step6/melt/`, reproduces every pair's page, class, property and
overall F1 to six decimals.

- **Pages:** kgmatch ties DogMa on Marvel, swg and swtor and is 0.016–0.019 ahead on the
  two Star Trek pairs. TIM is 0.02 ahead on Marvel.
- **Classes:** TIM is clearly best on the two Star Trek pairs (0.96 against 0.83 and 0.78).
  Those reference pairs are few (14 and 13).
- **How much of the possible LLM gain was realised:** 75–83% on the Star Trek pairs and
  swg, 46% on Marvel and 37% on swtor.
- **Marvel:** the LLM's answer agreed with the reference on 57% of the test reference
  pages it was asked about (77–88% on the other pairs). Of the 70 disagreements where the
  reference page was in the list, 31 are about which Marvel universe is meant. The
  reference maps MCU pages to the bare or Earth-616 page. The LLM picked the Earth-199999
  (MCU) page instead (20 cases), or answered "none" when the reference page was the
  Earth-616 one (11).
- **Anchor re-pointing** was switched on by its validation check for the two Star Trek
  pairs only. On Marvel the check was right to switch it off: on test it would have fixed
  26 anchors and broken 215.

### Run

The KG-track code needs `pyoxigraph` (streaming RDF/XML). The `kgcandgen` virtual
environment has it, together with every other dependency. A full run (prepare, route,
match, about 3.6 hours on an M4 Pro, almost all of it LLM time) runs in a tmux session, with
`caffeinate` keeping the Mac awake:

```bash
scripts/run_kgtrack.sh
```

```bash
tmux attach -t kgtrack
```

The script starts `ollama serve` with 4 parallel requests when it is not running. Stages
can also run on their own:

```bash
../kgcandgen/venv/bin/python -m kgmatch.kgtrack --stage prepare
```

```bash
../kgcandgen/venv/bin/python -m kgmatch.kgtrack --stage route
```

```bash
../kgcandgen/venv/bin/python -m kgmatch.kgtrack --stage match --no-llm
```

- **`prepare`** writes each pair's state to `results/kgtrack/state/`, together with each
  wiki's random page sample (`wiki_<name>.sample.json`). The longest step is embedding
  about 230,000 Marvel pages once. Embeddings are cached in `.cache/embeddings/`.
- **`route`** needs all five states and prints the expected number of LLM calls with the
  no-LLM and perfect-LLM F1 bounds. It writes `state/routing.pkl` and
  `state/route_check.json`, or `state/routing.<setting>.pkl` and
  `state/route_check.<setting>.json` for a held-out setting. The held-out settings need
  states from the current `prepare` stage.
- **`match`** asks the LLM, caching every answer in `.cache/llm_kg_gemma4_26b.jsonl`, so a
  stopped run resumes where it was. It writes `results/kgtrack/<pair>/` (`alignment.rdf`
  in the reference's orientation, `report.md`, `metrics.json`, `predictions.csv`,
  `llm_decisions.jsonl`) and `results/kgtrack/summary.md`. A held-out setting writes to
  `results/kgtrack/<setting>/` instead. In a held-out setting, `match` first answers every
  pair's anchor checks, since each pair's re-pointing decision rests on the other pairs'
  answers.

Options:

| Option | Default | What it sets |
|---|---|---|
| `--accept-precision` | 0.97 | precision the auto-accept region must reach: on validation pages (`split`), or the mean router score (held-out, label-free) |
| `--held-out-thresholds` | `label-free` | held-out settings: thresholds from the pair's own scores, or `training-pairs` |
| `--budget` | 0.02 | reject budget: share of recoverable reference pages (`split`) or of expected matches (held-out, label-free) |
| `--no-dense PAIR ...` | none | prepare these pairs without dense scores |
| `--limit-llm N` | none | ask at most N questions per kind and pair, for testing |
| `--pairs` | all | pairs to prepare and match |
| `--prompt-text` | `names` | how the prompts describe the two wikis: `names`, `generic` or `curated` (see above) |
| `--train-on` | `split` | what everything learned comes from: `split`, `other-pairs` or `unrelated-pairs` (route and match) |
| `--demos` | `auto` | solved examples: `own` (validation pages, `split` only), `other-pairs` (held-out settings only) or `none`; `auto` is `own` with `split` and `none` otherwise |

## Install and run

Python 3.12. kgmatch has its own virtual environment, `venv/` in this folder (not in git):

```bash
python3.12 -m venv venv && venv/bin/pip install -r requirements.txt
```

- **The pinned versions.** `requirements.txt` pins the pipeline's packages to the versions
  the frozen ontology runs recorded in their `run_info.*.json`.
- **The KG track is different.** Its paper runs used `../kgcandgen/venv`, with numpy 2.4.2,
  torch 2.15.0 and sentence-transformers 6.3.0, and its scripts still default to that venv.
- **Where the stored results came from.** The stored ontology results were produced with
  `../kgsemembed/venv`. This venv gives bitwise-identical BioLORD embeddings and passes
  all tests, `pyoxigraph` included.
- **The run script.** `scripts/run_ontology_paper.sh` uses `venv/` when it exists.
- **DeepOnto.** It is installed only for the scorer check in
  `results/ontology_paper/deeponto_check/`. It needs a Java runtime, set through
  `JAVA_HOME`.

The LLM runs locally through Ollama:

```bash
ollama serve
```

```bash
ollama pull gemma4:26b
```

Run a preset. The defaults are the step 2 choices (see the evaluation protocol):
- placeholder prompt text;
- generic string rules;
- the neutral "ignore" line;
- three of the pair's own solved examples;
- BioLORD-2023 for every preset.

The stored `results/<preset>/` runs used the hand-written text. To reproduce them from
the cache, add `--prompt-text curated --string-rules curated --ignore-rule fixed --demos
none`, plus `--embedding-model BAAI/bge-large-en-v1.5` for `anatomy`. `anatomy` reads `../kgsemembed/data/d2_anatomy/`; `ncit-doid`
and `neoplas` read `$KGMATCH_DATA_ROOT/oaei.webdatacommons.org/bio-ml-equiv-supervised/2022/`
(`ncit-doid/`, `snomed.neoplas-ncit.neoplas/`; default root `~/oaei_track_cache`,
the same layout as `kgcandgen`'s data root).
Results go to `results/<preset>/`:

```bash
venv/bin/python -m kgmatch --preset anatomy
```

```bash
venv/bin/python -m kgmatch --preset ncit-doid
```

```bash
venv/bin/python -m kgmatch --preset neoplas
```

Phases 1-2 only (no LLM, about a minute):

```bash
venv/bin/python -m kgmatch --preset ncit-doid --no-llm --out results/ncit-doid_nollm
```

Another ontology pair:

```bash
venv/bin/python -m kgmatch --source a.owl --target b.owl --reference ref.rdf --validation-reference train.rdf --source-name "the FOO ontology" --target-name "the BAR ontology" --domain "rare diseases" --out results/foo_bar
```

Useful options: `--k1` / `--k2` (candidate and shortlist sizes), `--embedding-model`,
`--llm-model` (any local Ollama model), `--anchor-precision`, `--target-precision`,
`--prompt-text`, `--string-rules`, and `--source-name`, `--target-name`, `--domain`,
`--qualifiers`, `--llm-rule` and `--tiebreak-rule` (prompt wording, overriding `--prompt-text`), `--no-tiebreak`
(greedy 1:1 filter instead of the LLM), `--seed`. Embeddings and LLM
answers are cached under `.cache/`, so a re-run with the same settings takes about
a minute. Tests: `venv/bin/python -m pytest tests -q`.

## Outputs (`results/<preset>/`)

| File | Contents |
|---|---|
| `alignment.rdf` | the final alignment in OAEI format |
| `report.md` | result tables, routing counts, anchor tiers, tuned settings, benchmark-protocol scores, timings |
| `metrics.json` | every number in the report |
| `predictions.csv` | one row per source class: route, prediction, deciding phase or anchor tier, confidence, gold, LLM reason, whether it won or lost a tiebreak |
| `llm_decisions.jsonl` | every close-call LLM decision: shortlist, choice, reason, gold |
| `tiebreaks.jsonl` | every tiebreak: target, claimants (confidence, deciding phase, reference match), winner, reason |

## Code

| File | Role |
|---|---|
| `kgmatch/ontology.py` | OWL loading (labels, exact and related synonyms, is-a, part-of), OAEI alignment read/write |
| `kgmatch/anchors.py` | the four anchor tiers and the variant normaliser (generic or curated string rules) |
| `kgmatch/onto_text.py` | prompt text for the ontology pipeline: placeholder, IRI names, LLM-described, and the first runs' curated text |
| `kgmatch/phase1_candidates.py` | char n-gram candidates |
| `kgmatch/phase2_embeddings.py` | verbalisation, cached encoder, score fusion |
| `kgmatch/phase3_llm.py` | close-call and tiebreak prompts, Ollama client with on-disk answer cache |
| `kgmatch/pipeline.py` | presets, splits, tuning (anchor and 1:1 gating), routing, 1:1 conflicts (tiebreak and greedy filter), metrics and benchmark scoring, report, CLI |
| `kgmatch/evaluation.py` | Recall@k, MRR, accuracy, P/R/F1 |
| `kgmatch/kg_loader.py` | KG track: streaming DBkWik loader (pages, links, types, abstracts, classes, properties) |
| `kgmatch/kg_pairs.py` | KG track: page candidates, anchors and anchor check, link-based candidates, pair features, pooled pair scorer and router, reject budget |
| `kgmatch/kg_llm.py` | KG track: page, schema and wiki-description prompts, solved-example selection, cached parallel Ollama client |
| `kgmatch/kg_curated.py` | KG track: the first run's hand-written per-dataset prompt text, for comparison only |
| `kgmatch/kgtrack.py` | KG track: pair discovery, prepare / route / match stages, prompt text, 1:1 assembly, scoring, reports, CLI |
| `scripts/run_kgtrack.sh` | KG track: full run in tmux under caffeinate, starting Ollama if needed |

## Reproducing the paper

The paper ("Spending the LLM Only Where It Matters", submitted to JIIS) uses the frozen runs
under `results/ontology_paper/` and `results/kgtrack_generic/`. The release tag `jiis-paper-v1`
marks the code and results it cites; the earlier tags `kgtrack-paper-v1`, `ontology-paper-v1`,
`ontology-paper-v1-bioml2024-r2` and `ontology-paper-v1-bioml-more` are the code the runs used
(Online Resource 3). Git tracks every metric, report and analysis output; the larger run outputs
and the caches are in two data archives (`paper/release/archive_README.md`), archived with the
code on Zenodo as `10.5281/zenodo.25123127` (https://doi.org/10.5281/zenodo.25123127).

1. Check out `jiis-paper-v1` and install as under "Install and run".
2. Download the datasets into `$KGMATCH_DATA_ROOT` (default `~/oaei_track_cache`), as listed in
   the paper's Online Resource 3. They are not redistributed here.
3. Extract the runs archive at the repository root and check it:

```bash
tar -xzf kgmatch-jiis-paper-v1-runs.tar.gz
```

```bash
shasum -a 256 -c release/MANIFEST.runs.sha256
```

4. Regenerate every number, table, chart and prompt listing of the paper, and compare them with
   the submitted ones (`paper/README.md`):

```bash
venv/bin/python paper/make_numbers.py && venv/bin/python paper/make_prompts.py
```

```bash
git diff --exit-code paper/generated
```

5. To replay a run from its saved answers, extract the replay archive the same way and rerun it
   with the frozen settings (`scripts/run_ontology_paper.sh`, `scripts/run_kgtrack_paper.sh`).
   Every prompt then finds its answer in `.cache/`, so no question goes to the LLM. Asking
   again is not exactly repeatable, and new answers need Ollama 0.40.16 (Online Resource 3).

## Licence and data

The code is under the MIT licence (`LICENSE`); cite it with `CITATION.cff` or the entry below. The datasets keep
their own terms: Bio-ML is distributed under CC BY 4.0, and the KG track's pages come from Fandom
wikis through DBkWik. Tracked files and the data archives quote dataset text (class labels and
synonyms in predictions, LLM reasons, error samples and the hand-check workbook; wiki titles and
abstracts in the KG material), which stays under its source's terms.

```bibtex
@software{sawant_kgmatch_2026,
  author    = {Sawant, Savita Kiran},
  title     = {kgmatch: Spending the LLM Only Where It Matters in Ontology and Knowledge Graph Matching},
  year      = {2026},
  version   = {jiis-paper-v1},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25123127},
  url       = {https://doi.org/10.5281/zenodo.25123127}
}
```
