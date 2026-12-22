# Risk Register

| ID | Risk | Severity | Mitigation / current state |
|---|---|---|---|
| R1 | No historical book files in the initial repository tree | High | No books claimed as processed; ingestion waits for sourced texts. |
| R2 | Lexical classifier may miss archaic forms or misread context | High | Small explainable vocabulary; all labels remain REVIEW_REQUIRED. Specialist review NOT RUN. |
| R3 | OCR heuristics can miss plausible but incorrect text | High | Explicitly heuristic; scan comparison required. NOT RUN. |
| R4 | Publication year alone does not establish rights | Critical | Detailed rights layers and evidence URI required; no automatic clearance. |
| R5 | Modern editions/translations/scans may have separate rights | Critical | Separate fields and fail-closed export gate. Actual rights review NOT RUN. |
| R6 | Page/chapter segmentation may not match complex layouts | Medium | Only explicit headings split chapters; no fabricated boundaries. |
| R7 | SQLite FTS5 may be unavailable in a custom Python build | Medium | Runtime environment check and CI validation pending. |
| R8 | Apple Cider specialist runner unavailable | High | Work orders and registry recorded as NOT_DISPATCHED; no false agent-execution claim. |
| R9 | Tests have not completed | High | GitHub Actions run 51019095516 was queued; do not treat acceptance as passed. |
