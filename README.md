# 5-Senses-Training

A Python toolkit for training-data preparation, bibliographic metadata, and a separate classical five-senses historical collection. The existing commands remain available:

- `mte fetch` — fetch openly licensed dataset files and write manifests.
- `mte index` — process bibliographic metadata.
- `mte combos` — rank transformer settings for a target GPU memory budget.

## Classical five-senses historical collection

The `classical_senses` package organizes historical books and periodicals around **sight, hearing, smell, taste, and touch**. It supports multi-label evidence, chapter segmentation, OCR quality heuristics, SQLite full-text indexing, provenance metadata, and rights-aware export filtering.

### Discover and download historical source material

The new `five-senses-corpus` command searches Internet Archive metadata for books, magazines/periodicals, and image collections. It records bibliographic metadata first, then downloads supported public files (PDF, EPUB, DjVu, text/XML sidecars, and page-image formats) into a local corpus directory with source metadata, file hashes, and a per-item manifest.

```sh
pip install -e '.[test]'
# Metadata discovery only; no files are downloaded:
five-senses-corpus discover --query 'botany OR cookery OR optics' --media all --rows 50 --output corpus/discovery.json

# Download a bounded set from that manifest:
five-senses-corpus download corpus/discovery.json --root corpus/downloads --max-items 25

# Send downloaded PDFs and page images to the separate OCR repository:
five-senses-corpus ocr --root corpus/downloads --ocr-repo ../OCR --output corpus/ocr --archive-export
```

Or run the stages together:

```sh
five-senses-corpus run --query 'historical magazine botany' --media all --rows 25 --max-items 25 --ocr-repo ../OCR --archive-export
```

The OCR checkout is used in place; it is not copied, imported as a package dependency, or merged into this repository. The handoff invokes its `ocr_pipeline.py`; when requested, it also invokes `archive_cli.py export` to produce ALTO and hOCR. The OCR repository's own engine dependencies must be installed separately.

### Rights and scope

Local acquisition is not redistribution approval. Provider-accessible items are downloaded for local research/OCR with `rights_status=UNVERIFIED` and `redistribution_eligible=false` until the work, edition, translation, scan, OCR output, hosting terms, and redistribution permission have been independently reviewed. No date-only public-domain assumptions are made. Respect provider access controls and terms.

This historical collection is not the `ljrseals-dev/5-Senses` software framework and is not the Talkie-PD project. Neither repository is imported or merged here.

## Install and test

```sh
pip install -e '.[test]'
pytest
```
