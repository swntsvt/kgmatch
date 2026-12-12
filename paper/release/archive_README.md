# kgmatch release data archives

Two archives accompany the release tag of the repository (https://github.com/swntsvt/kgmatch); both are
archived with the code on Zenodo, https://doi.org/10.5281/zenodo.25123127.
Extract each at the root of a checkout of that tag; every file lands at the path the code reads.

| Archive | Contents | Needed for |
|---|---|---|
| `kgmatch-<tag>-runs.tar.gz` | `.cache/llm_*.jsonl`, every LLM answer of the paper's runs, keyed by the SHA-256 of its prompt; the outputs of the frozen runs under `results/ontology_paper/` and `results/kgtrack_generic/` that git does not track (`predictions.csv`, `llm_decisions.jsonl` and `alignment.rdf` of each of the 21 runs) | regenerating the paper's numbers (`paper/make_numbers.py`) and reading every decision |
| `kgmatch-<tag>-replay.tar.gz` | `results/kgtrack_generic/state/*.pkl` (the KG track's prepared states and routings) and `.cache/embeddings/*.npy` (the encoder cache) | replaying the runs from the saved answers without new LLM calls or re-encoding |

Each archive carries `release/MANIFEST.<name>.sha256` with the SHA-256 of every file in it:

```bash
shasum -a 256 -c release/MANIFEST.runs.sha256
```

## What is not included

The datasets themselves. Download them from their releases (the paper's Online Resource 3 lists
the sources and MD5s): the OAEI Knowledge Graph track v4, Anatomy and Bio-ML 2022 through MELT's
track repository, Bio-ML 2024 from Zenodo record 13119437.

## Licences

The code is MIT (see `LICENSE` in the repository). The archives contain text derived from the
datasets: class labels and synonyms quoted in LLM reasons and predictions, and wiki page titles
and abstracts in the KG states. That text stays under its source's terms: Bio-ML is distributed
under CC BY 4.0 (He et al., Bio-ML; Zenodo record 13119437), and the KG track's pages come from
Fandom wikis through DBkWik, whose text is generally CC BY-SA. Attribute the datasets when reusing
it.

## Security note

The `.pkl` files of the replay archive are Python pickles: loading one can run code. Load them
only from this archive, checked against its manifest.
