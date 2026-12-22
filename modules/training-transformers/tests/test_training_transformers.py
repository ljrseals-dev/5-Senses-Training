"""Offline tests for the training-transformers metadata module.

These tests use only a tiny synthetic Parquet file – no network, no real dataset.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from training_transformers.downloader import (
    ALLOWED_COLUMNS,
    DROP_COLUMNS,
    inspect_parquet_footer,
    select_columns,
    process_one_file,
    sha256_of,
    write_json,
)


def _make_synthetic_parquet(path: Path, rows: int = 20) -> None:
    """Create a small Parquet file containing both allowed and forbidden columns."""
    data = {
        "id": [f"md5:{i:032x}" for i in range(rows)],
        "title": [f"Title {i}" for i in range(rows)],
        "author": [f"Author {i}" for i in range(rows)],
        "publisher": [f"Pub {i}" for i in range(rows)],
        "year": list(range(2000, 2000 + rows)),
        "language": ["en", "fr", "de", "en", "zh"] * (rows // 5 + 1),
        "content_type": ["book_fiction"] * rows,
        "doi": [None] * rows,
        "dois": [[] for _ in range(rows)],
        "isbn13": [None] * rows,
        "isbn13s": [[] for _ in range(rows)],
        "openlibrary_ids": [[] for _ in range(rows)],
        "source": ["test"] * rows,
        # Forbidden columns that must be dropped
        "md5": [f"{i:032x}" for i in range(rows)],
        "description": ["This is free text that must never be kept"] * rows,
        "comments": [["comment"]] * rows,
        "cover_url": ["https://example.com/cover.jpg"] * rows,
        "has_aa_downloads": [True] * rows,
        "original_filename": ["book.epub"] * rows,
    }
    # Truncate language list to exact length
    data["language"] = data["language"][:rows]
    table = pa.table(data)
    pq.write_table(table, path, compression="zstd")


def test_inspect_footer(tmp_path: Path):
    p = tmp_path / "sample.parquet"
    _make_synthetic_parquet(p, rows=12)
    report = inspect_parquet_footer(p)
    assert report["num_rows"] == 12
    assert report["num_row_groups"] >= 1
    names = {c["name"] for c in report["columns"]}
    assert "id" in names
    assert "md5" in names  # still present in raw footer


def test_select_columns_drops_forbidden(tmp_path: Path):
    p = tmp_path / "sample.parquet"
    _make_synthetic_parquet(p)
    table = pq.read_table(p)
    curated = select_columns(table)
    kept = set(curated.column_names)
    assert kept.issubset(set(ALLOWED_COLUMNS))
    assert "md5" not in kept
    assert "description" not in kept
    assert "cover_url" not in kept
    assert "has_aa_downloads" not in kept
    assert "id" in kept
    assert "title" in kept
    assert "language" in kept


def test_process_one_file_partitions_and_filters(tmp_path: Path):
    raw = tmp_path / "raw" / "part-00-0000.parquet"
    raw.parent.mkdir(parents=True)
    _make_synthetic_parquet(raw, rows=15)

    curated_root = tmp_path / "curated"
    schema_dir = tmp_path / "reports" / "schema"
    result = process_one_file(raw, curated_root, "aarecords", schema_dir)

    assert result["num_rows"] == 15
    assert result["rows_written"] == 15
    assert "id" in result["columns_kept"]
    assert "md5" not in result["columns_kept"]

    # Check partition directories exist
    partitions = list(curated_root.glob("collection=aarecords/language=*"))
    assert len(partitions) >= 1

    # Re-read one curated file and confirm only allowed columns
    for part_dir in partitions:
        for f in part_dir.glob("*.parquet"):
            t = pq.read_table(f)
            assert set(t.column_names).issubset(set(ALLOWED_COLUMNS))
            assert "description" not in t.column_names


def test_sha256_and_write_json(tmp_path: Path):
    p = tmp_path / "x.bin"
    p.write_bytes(b"hello world")
    digest = sha256_of(p)
    assert len(digest) == 64

    out = tmp_path / "manifest.json"
    write_json(out, {"ok": True})
    assert out.exists()
    data = json.loads(out.read_text())
    assert data["ok"] is True


def test_allowed_columns_do_not_overlap_drop_list():
    overlap = set(ALLOWED_COLUMNS) & DROP_COLUMNS
    assert not overlap, f"Overlap between allowed and drop lists: {overlap}"


def test_license_dry_run_resume_manifest_and_mismatch(tmp_path, monkeypatch):
    from types import SimpleNamespace as NS
    from training_transformers import downloader as d

    src = tmp_path / "src.parquet"
    _make_synthetic_parquet(src)
    names = [f"data/aarecords/part-00-000{i}.parquet" for i in (0, 1)]
    lfs = NS(sha256=d.sha256_of(src))
    info = NS(sha="abc", card_data={"license": "mitnc-1.0"},
              siblings=[NS(rfilename=n, size=src.stat().st_size, lfs=lfs) for n in names])

    def fake_download(repo, name, local_dir, **kwargs):
        target = Path(local_dir) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(src.read_bytes())
        return str(target)

    monkeypatch.setattr(d, "HfApi", lambda: NS(dataset_info=lambda *a, **k: info))
    monkeypatch.setattr(d, "hf_hub_download", fake_download)
    out = tmp_path / "out"
    ok = {"out_root": out, "accept_license": "mitnc-1.0"}

    assert d.download_and_curate(out_root=out, dry_run=True) == 0
    assert d.download_and_curate(out_root=out) == 1  # license not accepted
    assert not out.exists()

    assert d.download_and_curate(**ok) == 0
    assert d.download_and_curate(parts=["part-00-0001.parquet"], **ok) == 0
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["totals"]["files"] == 2

    with monkeypatch.context() as m:
        m.setattr(d, "process_one_file", lambda *a: pytest.fail("rebuilt"))
        assert d.download_and_curate(**ok) == 0

    lfs.sha256 = "0" * 64
    assert d.download_and_curate(**ok) == 1


def test_max_year_filter(tmp_path: Path):
    raw = tmp_path / "part-00-0000.parquet"
    _make_synthetic_parquet(raw, rows=15)  # years 2000-2014
    result = process_one_file(raw, tmp_path / "c", "aarecords", tmp_path / "s", None, 2004)
    assert result["rows_written"] == 5
