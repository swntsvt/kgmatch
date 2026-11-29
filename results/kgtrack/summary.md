# KG track v4: kgmatch results

Pooled pair scorer and router over the five pairs; reject budget and accept target per `metrics.json`. Instance scores are on each pair's test split.

| Pair | Pages F1, no LLM | Pages P | Pages R | **Pages F1** | Classes F1 | Properties F1 | Overall F1 (all) | LLM questions | LLM min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| marvelcinematicuniverse-marvel | 72.9 | 86.2 | 74.5 | **79.9** | 100.0 | 100.0 | 80.0 | 3216 | 51 |
| memoryalpha-memorybeta | 89.8 | 95.9 | 93.4 | **94.6** | 83.3 | 95.2 | 94.5 | 3785 | 52 |
| memoryalpha-stexpanded | 93.6 | 97.9 | 95.9 | **96.9** | 78.3 | 95.1 | 96.6 | 2147 | 33 |
| starwars-swg | 79.1 | 92.8 | 86.8 | **89.7** | 100.0 | 100.0 | 90.4 | 3521 | 55 |
| starwars-swtor | 91.0 | 93.7 | 92.0 | **92.9** | 96.6 | 97.3 | 93.3 | 903 | 12 |
