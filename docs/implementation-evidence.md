# FIVE-SENSES-TRAINING-01 Implementation Evidence

## Baseline and branch

- Repository: `ljrseals-dev/5-Senses-Training`
- Base branch: `main`
- Base commit: `49920d6478cb444e85d371216e8e3e3f0d2fde2b`
- Work branch: `apple-cider/five-senses-training-01`
- Implementation head at this evidence capture: `11af74ea2933b716f80ded6fb22cb3b7b25588b5`
- Branch updates were fast-forward only; no force-push or direct main commit.

## Discovery

- Initial tracked tree contains existing source, tests, metadata tools and training utilities; no historical book text collection was found.
- Existing `mte fetch`, `mte index`, and `mte combos` utilities were preserved.
- Existing metadata downloader is explicitly metadata-only; it is not treated as a book ingestion engine.
- No source books were processed by this change.

## Implementation

A new `classical_senses` package provides five-domain taxonomy, metadata records, deterministic lexical multi-label discovery, explicit chapter splitting, OCR heuristic reporting, SQLite/FTS5 index helpers, detailed rights provenance gates, duplicate discovery, and citation-required lesson assembly.

## Test evidence

- GitHub Actions push run `51019517405` on head `11af74ea2933b716f80ded6fb22cb3b7b25588b5`: **SUCCESS**. Exact pytest output: `18 passed in 0.81s`.
- GitHub Actions pull-request run `51019528460` for PR #1 on the same head: **SUCCESS**. Exact pytest output: `18 passed in 0.52s`.
- Earlier run `51019095516`: **FAILURE**, 15 passed / 1 failed because the OCR test fixture had one replacement character but expected two. Corrected in `11af74ea2933b716f80ded6fb22cb3b7b25588b5`; subsequent push and PR runs passed.
- Local clone/test execution: NOT RUN; the container could not resolve github.com. GitHub Actions provided the executed test evidence.

## Execution limitations

- Apple Cider specialist executor was not available in this session; specialist work orders were recorded but not dispatched. The implementation was authored through repository Git operations, not represented as an Apple Cider multi-agent run.
- Independent reviewer: NOT RUN.
- OCR comparison against scans: NOT RUN; no scans or book texts were present.
- Rights verification for actual books: NOT RUN; no book editions or source records were present.

## Known limitations

- Classification vocabulary is a small, explainable seed lexicon; review is mandatory.
- Confidence is a deterministic lexical score, not a probability.
- OCR score is a heuristic and cannot certify correctness.
- Chapter splitting recognizes explicit heading patterns only.
- Page markers are retained, but complex page-to-paragraph layout reconstruction is not implemented.
- Duplicate discovery reports candidates only; it never merges records.
- Rights approval requires evidence for the underlying work, modern edition, translation, scan, OCR output, hosting terms, and redistribution permission. No material is approved by this implementation alone.
- SQLite FTS5 availability depends on the Python SQLite build.
