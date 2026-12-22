"""Training-transformers metadata index module for 5-Senses.

Downloads and curates bibliographic METADATA only from the
Anna's Archive index Parquet snapshot on Hugging Face.
Never downloads books, papers, covers, or file content.
"""

from .downloader import (
    DEFAULT_DATASET,
    DEFAULT_COLLECTION,
    DEFAULT_PART,
    ALLOWED_COLUMNS,
    DROP_COLUMNS,
    download_and_curate,
)

__all__ = [
    "DEFAULT_DATASET",
    "DEFAULT_COLLECTION",
    "DEFAULT_PART",
    "ALLOWED_COLUMNS",
    "DROP_COLUMNS",
    "download_and_curate",
]
