# Specialist Work Orders

All work orders below are recorded for the Apple Cider conductor. Current execution state is `NOT_DISPATCHED` because no specialist executor was available. These are not completed reviews.

1. **Repository Architect** — map existing package boundaries, preserve the MTE utilities, review packaging and ensure the new classical collection remains isolated from the separate 5-Senses framework and Talkie-PD.
2. **Historical Book Research Specialist** — define bibliographic evidence requirements for authors, dates, editions, source institutions, scans and page-level citations; do not invent or approve book records.
3. **Classical Five-Senses Subject Specialist** — challenge the taxonomy and lexical seed terms; verify multi-label examples and flag historically ambiguous uses.
4. **OCR and Text Processing Engineer** — validate text preservation, chapter segmentation, page markers, OCR corruption heuristics and deterministic checksums against real scans when supplied.
5. **Knowledge Indexing Engineer** — review SQLite schema, FTS5 behavior, metadata queries, cross-domain indexing and duplicate discovery.
6. **Educational Content Engineer** — validate source-cited lesson assembly and ensure modern explanations remain separate from historical quotations.
7. **Rights and Provenance Specialist** — review underlying-work, edition, translation, scan, OCR, hosting and redistribution rights independently; keep unverified records out of exports.
8. **Security Engineer** — inspect input handling, paths, SQLite queries, dependency footprint, external access and export boundaries.
9. **Test Engineer** — run all tests, add adversarial fixtures, capture exact output and CI run IDs; mark unavailable checks NOT RUN.
10. **Independent Reviewer** — independently challenge classification accuracy, historical claims, rights assumptions, test evidence and all acceptance gates.

## Shared-file coordination

The repository implementation was committed as a small package and tests. The work orders are pending; no specialist was allowed to edit shared files concurrently.
