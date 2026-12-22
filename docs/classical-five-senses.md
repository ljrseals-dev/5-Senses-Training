# Classical Five-Senses Historical Collection

## Scope

This layer organizes historical books and educational materials around the classical human senses: sight, hearing, smell, taste, and touch. It is independent of the separate `ljrseals-dev/5-Senses` software framework and of the Talkie-PD corpus project.

## Current repository baseline

The initial tracked repository contains transformer/data utilities and bibliographic metadata tooling, not an identifiable set of book-text files. No books are claimed as ingested by this implementation. The new package provides infrastructure for future, explicitly sourced text records.

## Data flow

1. Supply a UTF-8 transcription as an input file; the tool does not acquire books or assert rights.
2. Supply bibliographic metadata and a stable book identifier.
3. Ingestion preserves the original text bytes as decoded UTF-8 content, computes a SHA-256 digest, records page markers, splits only on explicit chapter-like headings, and reports heuristic OCR indicators.
4. The lexical classifier emits multi-label evidence records with a confidence score. Every automated label remains `REVIEW_REQUIRED`; the score is a deterministic heuristic, not a probability.
5. Store book, passage, and classification records in SQLite/FTS5 using the library API.
6. Export only records with `PUBLIC_DOMAIN_VERIFIED` or `LICENSED_FOR_EXPORT` rights status. Unknown and unverified rights are excluded.
7. Educational lesson assembly requires book and passage identifiers for every source passage. It does not invent summaries or quotations.

## Five domains

The canonical taxonomy is `classical_senses/taxonomy.json`. A book or passage can carry labels in any combination of the five domains. The taxonomy is descriptive metadata, not a claim that a historical author used modern terminology.

## OCR limits

The OCR report detects obvious replacement characters, unexpected controls, and suspicious tokens. It cannot establish transcription accuracy. Compare the transcription against the scan or an authoritative edition before approving text.

## Rights model

Keep underlying-work status separate from edition, translation, scan, OCR transcription, hosting terms, and redistribution permission in project records and review notes. This first implementation uses a conservative book-level gate and does not infer public-domain status from publication year. A future rights review should add jurisdiction, authorship/death dates, edition and translation notices, source institution terms, and evidence URLs before changing a record to an approved export status.

## Commands

```sh
pip install -e '.[test]'
five-senses ingest path/to/transcription.txt --book-id example-001 --title 'Example title' --output build/example.json
five-senses search corpus.sqlite 'aromatic herbs' --sense smell
pytest
```

The ingest command emits a JSON package. Database construction can use `classical_senses.index` from Python; no book corpus is bundled or downloaded automatically.
