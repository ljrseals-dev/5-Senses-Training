# Training Transformers for Maximum Efficiency (5-Senses add-on)

Downloads and organizes bibliographic METADATA only. No books, papers or covers.

## Install

From a 5-Senses checkout:

    pip install ./addons/training-transformers

From GitHub, once this folder is committed and pushed:

    pip install "git+https://github.com/ljrseals-dev/5-Senses.git#subdirectory=addons/training-transformers"

## Run

    tt-download --dry-run
    tt-download --accept-license mitnc-1.0

Keep only records published up to a year:

    tt-download --accept-license mitnc-1.0 --max-year 1999 --out data/through-1999

Add `--collection aarecords_journals` for journal articles.

Output goes to `data/training-transformers/` under the current folder.
Keep that folder out of git.

Dataset: https://huggingface.co/datasets/maurienne-ai/annas_archive_index_2026-02-08_parquet
Its license (MITNC-1.0) excludes Anthropic and other parties it defines; read it first.
The code in this folder is MIT and does not change the dataset's terms.

## Test

    pip install "./addons/training-transformers[test]"
    python -m pytest addons/training-transformers/tests
