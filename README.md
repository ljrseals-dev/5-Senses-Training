# 5-Senses-Training

A small Python toolkit for training-data preparation and transformer configuration. The existing `mte` commands remain available:

- `mte fetch` — fetch openly licensed dataset files and write manifests.
- `mte index` — process bibliographic metadata only; it does not download book text.
- `mte combos` — rank transformer settings for a target GPU memory budget.

## Classical five-senses historical collection

The separate `classical_senses` package organizes historical book transcriptions around **sight, hearing, smell, taste, and touch**. It supports multi-label evidence, chapter segmentation, OCR quality heuristics, SQLite full-text indexing, provenance metadata, and rights-aware export filtering. See [the collection guide](docs/classical-five-senses.md).

This historical collection is not the `ljrseals-dev/5-Senses` software framework and is not the Talkie-PD project. Neither repository is imported or merged here.

## Install and test

```sh
pip install -e '.[test]'
pytest
```

No historical books are bundled by this repository change. Add only sourced materials with documented edition and rights evidence. Unknown rights remain excluded from approved redistribution exports.
