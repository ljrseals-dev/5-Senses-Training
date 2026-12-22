# 5-Senses-Training

A Python toolkit for training-data preparation, bibliographic metadata, and a separate classical five-senses historical collection. Existing commands remain available:

- mte fetch — fetch openly licensed dataset files and write manifests.
- mte index — process bibliographic metadata.
- mte combos — rank transformer settings for a target GPU memory budget.

## Global web and social metadata catalog

The new global-catalog command builds a unified metadata registry for websites, web captures, archives, research datasets, social-network exports, books, periodicals, images, audio, and video. It is metadata-first: discovery does not automatically download content or approve it for redistribution or model training.

~~~~sh
pip install -e '.[test]'
global-catalog init
global-catalog common-crawl-indexes
global-catalog common-crawl-url --url-pattern 'example.org/*' --limit 100
global-catalog internet-archive --query 'historical magazine botany' --rows 50
global-catalog huggingface-dataset --repo-id owner/dataset
global-catalog import-jsonl platform-export.jsonl
global-catalog stats
global-catalog export --format parquet --output corpus/global-catalog/records.parquet
~~~~

The registry stores source identity, canonical URL/domain, platform, resource type, language, dates, MIME type, byte size, content hash, asset references, observations, provenance, and independent discovery/download/rights/training states. Reddit, Bluesky, Mastodon, X, and other platform metadata can be imported through normalized JSONL from official APIs, user-authorized exports, or licensed research datasets.

Common Crawl crawl-index discovery is not a complete enumeration of all domains. URL-pattern lookup queries one crawl index; global coverage requires incremental processing of bulk index files or approved exports. SQLite is the portable starter catalog. For large-scale operation, partition Parquet by provider/crawl/date, use DuckDB for analytics, PostgreSQL for concurrent indexed serving, and object storage for large files.

See docs/GLOBAL-CATALOG.md for the schema, state model, scale boundary, and operating guidance.

## Classical five-senses historical collection

The classical_senses package organizes historical books and periodicals around **sight, hearing, smell, taste, and touch**. It supports multi-label evidence, chapter segmentation, OCR quality heuristics, SQLite full-text indexing, provenance metadata, and rights-aware export filtering.

### Discover and download historical source material

The five-senses-corpus command searches Internet Archive metadata for books, magazines/periodicals, and image collections. It records bibliographic metadata first, then downloads supported public files (PDF, EPUB, DjVu, text/XML sidecars, and page-image formats) into a local corpus directory with source metadata, file hashes, and a per-item manifest.

~~~~sh
pip install -e '.[test]'
# Metadata discovery only; no files are downloaded:
five-senses-corpus discover --query 'botany OR cookery OR optics' --media all --rows 50 --output corpus/discovery.json

# Download a bounded set from that manifest:
five-senses-corpus download corpus/discovery.json --root corpus/downloads --max-items 25

# Send downloaded PDFs and page images to the separate OCR repository:
five-senses-corpus ocr --root corpus/downloads --ocr-repo ../OCR --output corpus/ocr --archive-export
~~~~

Or run the stages together:

~~~~sh
five-senses-corpus run --query 'historical magazine botany' --media all --rows 25 --max-items 25 --ocr-repo ../OCR --archive-export
~~~~

The OCR checkout is used in place; it is not copied, imported as a package dependency, or merged into this repository. The handoff invokes its ocr_pipeline.py; when requested, it also invokes archive_cli.py export to produce ALTO and hOCR. The OCR repository's own engine dependencies must be installed separately.

### Rights and scope

Local acquisition is not redistribution approval. Provider-accessible items are downloaded for local research/OCR with rights_status=UNVERIFIED and redistribution_eligible=false until the work, edition, translation, scan, OCR output, hosting terms, and redistribution permission have been independently reviewed. No date-only public-domain assumptions are made. Respect provider access controls and terms.

This historical collection is not the ljrseals-dev/5-Senses software framework and is not the Talkie-PD project. Neither repository is imported or merged here.

## Install and test

~~~~sh
pip install -e '.[test]'
pytest
~~~~
