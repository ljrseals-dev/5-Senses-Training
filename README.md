# Training Transformers for Maximum Efficiency

One command, three independent modules.

    pip install .
    mte fetch --dry-run              # openly licensed text (Simple English Wikipedia)
    mte index --dry-run              # bibliographic metadata index
    mte combos --vram 12             # rank model settings for a 12 GB GPU

| Command | Folder | Output |
| --- | --- | --- |
| `mte fetch` | `modules/hf-fetch` | Parquet files, schema reports, manifest |
| `mte index` | `modules/training-transformers` | Filtered metadata; `--min-year`, `--max-year` |
| `mte combos` | `modules/combos` | Ranked settings, optional CSV |

## Data terms

`mte index` handles catalog metadata only: no books, papers or covers, and it is not
training text. The dataset is MITNC-1.0, which excludes Anthropic and other parties it
defines. Read it, then pass `--accept-license mitnc-1.0`.

The code is MIT. Each dataset keeps its own terms.

Related: https://github.com/ljrseals-dev/5-Senses
