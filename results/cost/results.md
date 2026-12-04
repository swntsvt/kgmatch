# Cost of the paper's frozen runs (2026-12-04)

Added because the paper argues that calling an LLM on every entity is slow, so reviewers will ask
for time, LLM calls and memory, and how they grow with size. Measured after the frozen runs; nothing
here changes a result.

- **`cost.py`** builds `cost.json` (the paper's Online Resource 3 table) from each run's
  `run_info` and `metrics.json`, the shared LLM answer cache and `cold.json`.
- **`measure_cold.py`** wrote `cold.json`: every step before the LLM, rerun with the frozen
  arguments on an empty embedding cache and without the LLM (ontology runs: `--no-llm`; KG track:
  `--stage prepare`, the five pairs in one process with one cache). It records wall time, the
  pipeline's timings and peak memory (`/usr/bin/time -l`). Commit 72f9ba8; outputs went to the
  session scratchpad.

| Run | Sources → targets | LLM questions (new) | s per answer | As run | Cold prep. | Peak memory |
|---|---|---|---:|---:|---:|---:|
| KG split | 90,255 → 598,213 pages | 12,938 (12,707) | 0.88 | 186 min | 62.2 min | 7.3 GiB |
| KG held-out | same | 24,195 (19,569) | 1.07 | 386 min | 62.2 min | 7.3 GiB |
| Anatomy | 2,737 → 3,298 | 1,360 (1,247) | 1.58 | 33 min | 0.3 min | 1.0 GiB |
| NCIt → DOID 2024 | 6,835 → 8,448 | 2,979 (2,969) | 1.61 | 80 min | 1.1 min | 2.3 GiB |
| neoplasms 2024 | 11,271 → 13,956 | 5,781 (5,781) | 1.58 | 153 min | 2.7 min | 3.9 GiB |
| OMIM → ORDO 2024 | 9,642 → 8,838 | 8,229 (8,223) | 1.48 | 204 min | 1.2 min | 2.1 GiB |
| pharm 2024 | 16,045 → 15,250 | 5,107 (5,107) | 1.44 | 123 min | 2.5 min | 3.5 GiB |
| body 2024 | 24,182 → 64,726 | 10,839 (10,839) | 1.71 | 312 min | 6.4 min | 7.6 GiB |

KG sources and targets are wiki pages summed over the five pairs. The LLM (gemma4:26b, Q4_K_M) adds
its 17 GB of weights.

**Findings:**
- **Ontology tasks:** almost all of the time is LLM time, 1.4–1.7 s per answer with four requests
  in parallel, so cost grows with the number of close calls. Everything before the LLM takes at
  most 6.4 min from scratch (body, against 64,726 FMA classes).
- **KG track:** encoding the wiki pages from scratch (BAAI/bge-large-en-v1.5) takes 62 min for
  the five pairs, a third of the split run's 186 min. The pairs that share a wiki do not share
  embeddings: the cache is keyed by the whole list of texts encoded, which differs by pair (11.1,
  19.4, 10.6, 11.9 and 9.1 min).
- **The frozen runs' recorded Phase 2 times leave out encoding:** they reused embeddings computed
  while the settings were tuned (for example Anatomy 0.2 s as run, 15.4 s cold).
- **Same routing:** every ontology rerun routes all source classes exactly as its frozen run
  did (`same_routes_as_frozen` in `cold.json`).
- **Answer reuse:** KG runs record new calls. For the ontology runs, `cost.py` estimates them from
  the append-only cache. Only 16 of the 32,935 Bio-ML 2024 questions came from the cache, and
  113 of Anatomy's 1,360. The KG held-out run reused 4,626 answers to prompts identical to
  earlier ones.
- **Every source asked (estimate):** at the same rate, asking the LLM once per source entity
  would take 22 h on the KG split run (instead of 3.1 h) and 11.5 h on body (instead of 5.2 h).
