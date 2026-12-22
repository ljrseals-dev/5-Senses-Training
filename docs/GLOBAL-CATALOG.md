# Global Web & Social Metadata Catalog

## Scope

A metadata discovery and registry layer for domains, web captures, archives, research datasets, social-network exports, books, periodicals, images, audio, and video. It is separate from bulk content acquisition and from classical five-senses classification.

The first implementation provides a SQLite registry, provenance observations, asset references, rights-evidence storage, JSONL streaming import/export, optional Parquet export, Common Crawl index discovery and bounded URL-pattern lookup, Internet Archive metadata search, and Hugging Face dataset metadata lookup. Reddit, Bluesky, Mastodon, X, and other platform exports enter through the normalized JSONL contract; platform-specific access must use official APIs, user-authorized exports, or appropriately licensed research datasets.

## Scale boundary

Common Crawl collinfo lists crawl indexes, not every domain. A CDX URL-pattern lookup is not global enumeration. Global-scale ingestion requires processing provider index files or approved bulk index exports. SQLite is the portable starter backend, not the final billion-row serving database. At scale, partition Parquet by provider/crawl/date, use DuckDB for analytics, PostgreSQL for concurrent indexed serving, and object storage for large source objects.

## Independent lifecycle states

Discovery: DISCOVERED, ACCESSIBLE, INACCESSIBLE, UNKNOWN.
Download: NOT_REQUESTED, PENDING, DOWNLOADED, BLOCKED, FAILED.
Rights: UNVERIFIED, REVIEW_REQUIRED, LICENSED, RESTRICTED, PUBLIC_DOMAIN_VERIFIED, UNKNOWN.
Training: NOT_REVIEWED, APPROVED, REJECTED, RESTRICTED.

A public URL, successful HTTP response, dataset-card license field, or platform visibility does not establish redistribution or training permission. Review the underlying work, edition/translation, scan/media, OCR/transcription, provider terms, and intended use independently.

## CLI

    pip install -e '.[test]'
    global-catalog init
    global-catalog common-crawl-indexes
    global-catalog common-crawl-url --url-pattern 'example.org/*' --limit 100
    global-catalog internet-archive --query 'historical magazine botany' --rows 50
    global-catalog huggingface-dataset --repo-id owner/dataset
    global-catalog import-jsonl platform-export.jsonl
    global-catalog stats
    global-catalog export --format parquet --output corpus/global-catalog/records.parquet

Discovery commands collect metadata only. They do not download page bodies, media, social posts, or dataset shards. JSONL imports retain original provider payloads in metadata/provenance when supplied.

## OCR handoff

The existing five-senses-corpus OCR flow remains the integration point for local PDF/image files and the separate ljrseals-dev/OCR checkout. This catalog stores resource and asset references; it does not change OCR engine behavior or claim that audio/video extraction is implemented by OCR.
