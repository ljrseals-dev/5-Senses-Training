# Classical Five-Senses Historical Collection

## Scope

This layer organizes historical books and educational materials around the classical human senses: sight, hearing, smell, taste, and touch. It is independent of the separate `ljrseals-dev/5-Senses` software framework and of the Talkie-PD corpus project.

## Metadata discovery and acquisition

The `five-senses-corpus` CLI currently provides an Internet Archive metadata/search adapter. It searches the `texts` and `image` media types, deduplicates records, and retains identifiers, title, creator, date, publisher, volume, issue, language, collection, subjects, rights statement, license URL, and source URLs. Periodicals are discoverable through the `texts` index and their volume/issue/collection metadata is retained when supplied by the provider.

Discovery is metadata-only:

```sh
five-senses-corpus discover --query 'historical botany' --media all --rows 50 --output corpus/discovery.json
```

Download selected discovery results into a local corpus directory:

```sh
five-senses-corpus download corpus/discovery.json --root corpus/downloads --max-items 25
```

The downloader preserves each item's provider metadata JSON, a per-item download manifest, source file names, file format/kind, source download URI, byte count, and SHA-256 digest. Supported files include PDF, DjVu, EPUB, TXT, XML/ALTO sidecars, JP2/JP2 ZIP, TIFF, JPEG, PNG, GIF, BMP, and WebP. Private and unsupported files are skipped. The default is bounded (25 items, 50 files per item, 1 GB per file); increase limits deliberately for larger batches.

`texts` includes books and periodicals indexed by the provider; `image` covers image collection records. Query terms and source collections should be chosen to target the desired historical material. This is not a claim that every digitized item on the Internet Archive, or every institution worldwide, has been retrieved.

## OCR integration

The OCR project is a separate checkout: [ljrseals-dev/OCR](https://github.com/ljrseals-dev/OCR). Point the corpus CLI at that checkout:

```sh
five-senses-corpus ocr --root corpus/downloads --ocr-repo ../OCR --output corpus/ocr --archive-export
```

The handoff invokes the OCR repository's `ocr_pipeline.py` on downloaded PDFs and common page-image formats. With `--archive-export`, it invokes `archive_cli.py export` for ALTO 4.2 and hOCR. With `--archive-index PATH`, it invokes the OCR repository's line-level search index. OCR outputs and command results are recorded in `ocr_handoff_manifest.json`. The OCR checkout and its engine dependencies must be installed separately; no OCR code is copied or merged into this project.

Plain-text sidecars and EPUBs are retained as original downloads. They can be ingested with `five-senses ingest` after extraction/selection; OCR is intended for scans and image-only PDFs. Original files are never overwritten by OCR derivatives.

## Current repository baseline

The initial tracked repository contained transformer/data utilities and bibliographic metadata tooling, not an identifiable set of historical book-text files. No books are claimed as processed by the initial implementation. The acquisition layer adds repeatable discovery and download support; actual collection processing occurs only when the user runs it against selected source records.

## Processing and indexing

1. Supply a UTF-8 transcription as an input file; ingestion preserves historical spelling and computes a SHA-256 digest.
2. Supply bibliographic metadata and a stable book identifier.
3. Chapter segmentation recognizes explicit heading patterns only; it does not invent boundaries.
4. OCR diagnostics are heuristic and require comparison against scans or authoritative transcriptions.
5. The lexical classifier emits multi-label evidence. Every automated label remains `REVIEW_REQUIRED`; its score is not a probability.
6. Store book, passage, and classification records in SQLite/FTS5.
7. Educational lesson assembly requires book and passage identifiers for every source passage.

## Rights model

Local acquisition and OCR processing are distinct from redistribution approval. Each downloaded item remains `rights_status=UNVERIFIED` and `redistribution_eligible=false` by default. The existing fail-closed rights gate separately considers underlying work, modern edition, translation, digitized scan, OCR output, hosting terms, redistribution permission, and evidence. Unknown rights remain excluded from approved redistribution exports. A provider's public download endpoint, license URL, or historical publication date alone is not treated as sufficient proof of all rights layers.

## Five domains

The canonical taxonomy is `classical_senses/taxonomy.json`. A book or passage can carry labels in any combination of sight, hearing, smell, taste, and touch. These are educational metadata categories, not software subsystems.

## Limits

- The initial source adapter is Internet Archive; other libraries require separate provider adapters and source-specific terms review.
- Search results are bounded by query, media type, page, and row limits.
- Downloaded JP2 ZIP/DjVu and other archival formats are preserved, but the current OCR handoff directly processes PDF and common raster formats only.
- OCR confidence and corruption scores are screening signals, not correctness certification.
- No book is automatically rights-cleared.
