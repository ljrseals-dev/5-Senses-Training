# FIVE-SENSES-TRAINING-01 Implementation Evidence

## Baseline and branch

- Repository: `ljrseals-dev/5-Senses-Training`
- Base branch: `main`
- Base commit: `49920d6478cb444e85d371216e8e3e3f0d2fde2b`
- Work branch: `apple-cider/five-senses-training-01`
- Corpus-acquisition implementation commit: `f08f4767a18e59cbc5e434fed891ba7e1b34a35a`
- Branch updates were fast-forward only; no force-push or direct main commit.

## Discovery

- Initial tracked tree contained existing source, tests, metadata tools and training utilities; no historical book text collection was found.
- Existing `mte fetch`, `mte index`, and `mte combos` utilities were preserved.
- The prior metadata-only bibliographic index did not download book texts.
- No source books or images were downloaded during this implementation change.

## Implementation

- Five-domain taxonomy and evidence-bearing multi-label classifier.
- UTF-8 text ingestion, explicit chapter segmentation, OCR heuristics, SQLite/FTS5 indexing, rights provenance, duplicate discovery, and citation-required lesson assembly.
- New Internet Archive adapter searches `texts` and `image` metadata; preserves bibliographic, periodical, source, license and rights fields.
- Bounded local acquisition supports PDF, DjVu, EPUB, TXT, XML/ALTO sidecars, JP2/JP2 ZIP, TIFF, JPEG, PNG, GIF, BMP and WebP; skips private and unsupported files.
- Per-item source metadata and download manifests retain source URLs, file names, file kinds, byte counts and SHA-256 digests.
- Plain-text sidecars are ingested without modernizing spelling.
- OCR handoff calls the separate `ljrseals-dev/OCR` checkout's `ocr_pipeline.py`. Optional `archive_cli.py export` creates ALTO/hOCR; optional `archive_cli.py index` updates its line-level search index. No OCR code is copied or merged.

## Test evidence

- GitHub Actions push run `51021032304` on `f08f4767a18e59cbc5e434fed891ba7e1b34a35a`: **SUCCESS** — exact pytest output: `27 passed in 1.00s`.
- GitHub Actions pull-request run `51021047357` on the same commit: **SUCCESS** — exact pytest output: `27 passed in 0.89s`.
- Earlier implementation-only runs `51019984238` and `51019999651`: **SUCCESS**, 18 tests each.
- Local clone/test execution: NOT RUN; the container could not resolve github.com. GitHub Actions provided executed test evidence.

## Execution limitations

- Apple Cider specialist executor was not available in this session; specialist work orders were recorded but not dispatched. This work was authored through repository Git operations, not represented as an Apple Cider multi-agent run.
- Independent reviewer: NOT RUN.
- No real historical source items have been downloaded or OCR-processed by this change.
- OCR engine/model installation and runtime integration: NOT RUN; the handoff is implemented and tested through mocked/unit-level boundaries, but no OCR engine was run.
- Rights verification for actual items: NOT RUN.

## Known limitations

- Internet Archive is the first metadata/download provider. Other institutions need source-specific adapters and terms review.
- Discovery is query- and page-bounded; it does not retrieve every item worldwide.
- Downloads are for local research/OCR. Every item remains `rights_status=UNVERIFIED` and `redistribution_eligible=false`; no automatic rights clearance.
- The OCR handoff directly processes PDFs and common raster images. DjVu/JP2 archival originals are retained but need conversion or an OCR-supported derivative before direct OCR.
- EPUBs and plain text are retained; this version automatically ingests TXT sidecars, not EPUB extraction.
- Classification vocabulary is a small explainable seed lexicon; review is mandatory.
- Confidence and OCR quality scores are heuristics, not probabilities or correctness certifications.
- Chapter splitting recognizes explicit heading patterns only.
- Duplicate discovery reports candidates only; it never merges records.
- SQLite FTS5 availability depends on the Python SQLite build.
