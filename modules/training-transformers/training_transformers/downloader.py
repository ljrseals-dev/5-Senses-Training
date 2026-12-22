"""Download and curate Anna's Archive bibliographic metadata index.

Strict rules enforced:
- Metadata ONLY. No books, papers, covers, magnet links, md5→download.
- Pin every file to a resolved commit hash.
- Default: single part (aarecords/part-00-0000.parquet).
- --dry-run and resume are mandatory behaviours.
- Verify SHA-256 against the dataset SHA256SUMS when available.
- Keep only the allowed columns; drop everything else (including free-text).
- Write curated Parquet partitioned by collection + language.
- Exact layout under data/training-transformers/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_DATASET = "maurienne-ai/annas_archive_index_2026-02-08_parquet"
DEFAULT_COLLECTION = "aarecords"
DEFAULT_PART = "part-00-0000.parquet"

# Only these columns may be retained (per project rules).
ALLOWED_COLUMNS = [
    "id",
    "title",
    "author",
    "publisher",
    "year",
    "language",
    "content_type",
    "doi",
    "dois",
    "isbn13",
    "isbn13s",
    "openlibrary_ids",
    "source",
]

# Explicit drop list (and any free-text / download-related fields).
DROP_COLUMNS = {
    "md5",
    "md5s",
    "original_filename",
    "cover_url",
    "other_cover_urls",
    "has_aa_downloads",
    "description",
    "comments",
    "other_titles",
    "other_authors",
    "other_publishers",
    "other_editions",
    "other_years",
    "other_descriptions",
    "filesize",
    "extension",
    "added_date",
    "year_raw",
    "edition",
    "languages",
    "sources",
    "source_shard",
    "source_line",
    "primary_source",
    "source_record_types",
    "language_codes_detected",
    "ddc",
    "lcc",
    "orcid_raw",
    "subjects",
    "oclc_holdings",
    "oclc_editions",
    "has_meaningful_problems",
    "file_problems",
    "better_ids",
    "catalog_ids",
    "isbn10s",
    "issns",
    "oclc_ids",
    "pmids",
    "lccns",
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def free_disk_bytes(path: Path) -> int:
    usage = shutil.disk_usage(path)
    return usage.free


def inspect_parquet_footer(path: Path) -> dict[str, Any]:
    """Read footer only – never load the whole file into memory."""
    pf = pq.ParquetFile(path)
    meta = pf.metadata
    schema = pf.schema_arrow
    return {
        "num_rows": meta.num_rows,
        "num_row_groups": meta.num_row_groups,
        "created_by": meta.created_by,
        "columns": [
            {"name": f.name, "type": str(f.type), "nullable": f.nullable}
            for f in schema
        ],
    }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_sha256sums(local_sums: Path) -> dict[str, str]:
    """Parse SHA256SUMS file into {relative_path: hexdigest}."""
    mapping: dict[str, str] = {}
    if not local_sums.exists():
        return mapping
    for line in local_sums.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            digest, rel = parts[0], parts[-1]
            # Normalize leading ./ or data/
            rel = rel.lstrip("./")
            mapping[rel] = digest
    return mapping


def select_columns(table: pa.Table) -> pa.Table:
    """Keep only ALLOWED_COLUMNS that actually exist; drop everything else."""
    keep = [c for c in ALLOWED_COLUMNS if c in table.column_names]
    return table.select(keep)


def process_one_file(
    raw_path: Path,
    curated_root: Path,
    collection: str,
    schema_dir: Path,
    min_year: int | None = None,
    max_year: int | None = None,
) -> dict[str, Any]:
    """Read a Parquet file in batches, project columns, write partitioned curated output."""
    footer = inspect_parquet_footer(raw_path)
    schema_report_path = schema_dir / f"{collection}_{raw_path.stem}.json"
    write_json(schema_report_path, footer)

    pf = pq.ParquetFile(raw_path)
    # Process row-group by row-group to stay memory-safe.
    writers: dict[str, pq.ParquetWriter] = {}
    total_rows = 0

    for rg in range(pf.num_row_groups):
        table = pf.read_row_group(rg)
        table = select_columns(table)
        if min_year is not None or max_year is not None:
            # Missing years and placeholders such as 0 are left out.
            keep = pc.greater_equal(table["year"], max(min_year or 1, 1))
            if max_year is not None:
                keep = pc.and_(keep, pc.less_equal(table["year"], max_year))
            table = table.filter(keep)
        if "language" not in table.column_names:
            # Fallback partition key
            lang_values = ["unknown"] * table.num_rows
        else:
            lang_col = table.column("language")
            lang_values = [
                (str(v.as_py()) if v.as_py() is not None else "unknown")
                for v in lang_col
            ]

        # Group rows by language for partitioning
        from collections import defaultdict
        buckets: dict[str, list[int]] = defaultdict(list)
        for i, lang in enumerate(lang_values):
            # Sanitize language for filesystem
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in lang) or "unknown"
            buckets[safe].append(i)

        for lang, indices in buckets.items():
            sub = table.take(indices)
            out_dir = curated_root / f"collection={collection}" / f"language={lang}"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / f"{raw_path.stem}.parquet.tmp"

            if lang not in writers:
                writers[lang] = pq.ParquetWriter(out_file, sub.schema, compression="zstd")
            writers[lang].write_table(sub)
            total_rows += sub.num_rows

    for w in writers.values():
        w.close()

    # Publish only after every row group was written; drop stale partitions first.
    part_root = curated_root / f"collection={collection}"
    for old in part_root.glob(f"language=*/{raw_path.stem}.parquet"):
        old.unlink()
    outputs = []
    for lang in sorted(writers):
        final = part_root / f"language={lang}" / f"{raw_path.stem}.parquet"
        final.with_name(final.name + ".tmp").replace(final)
        outputs.append(final)

    footer_names = {c["name"] for c in footer["columns"]}
    return {
        "raw_path": str(raw_path),
        "schema_report": str(schema_report_path),
        "num_rows": footer["num_rows"],
        "num_row_groups": footer["num_row_groups"],
        "columns_kept": [c for c in ALLOWED_COLUMNS if c in footer_names],
        "rows_written": total_rows,
        "outputs": [str(o) for o in outputs],
    }


def download_and_curate(
    dataset: str = DEFAULT_DATASET,
    revision: str = "main",
    collections: list[str] | None = None,
    parts: list[str] | None = None,
    out_root: Path = Path("data/training-transformers"),
    max_gb: float = 5.0,
    dry_run: bool = False,
    force: bool = False,
    accept_license: str | None = None,
    min_year: int | None = None,
    max_year: int | None = None,
) -> int:
    """Main entry. Returns process exit code."""
    collections = collections or [DEFAULT_COLLECTION]
    parts = parts or [DEFAULT_PART]

    api = HfApi()
    info = api.dataset_info(dataset, revision=revision, files_metadata=True)
    commit = info.sha
    print(f"Dataset: {dataset}")
    print(f"Resolved commit: {commit}")
    card = getattr(info, "card_data", None)
    license_id = card.get("license") if card else None
    print(f"License (card): {license_id or 'not declared'}")

    # Build candidate file list
    candidates = []
    for coll in collections:
        for part in parts:
            rfilename = f"data/{coll}/{part}"
            candidates.append(rfilename)

    # Also locate SHA256SUMS
    siblings = {s.rfilename: s for s in info.siblings}
    sums_name = "SHA256SUMS"
    has_sums = sums_name in siblings

    selected = []
    total_bytes = 0
    for rfn in candidates:
        if rfn not in siblings:
            print(f"WARNING: {rfn} not found in repo at this commit – skipping", file=sys.stderr)
            continue
        s = siblings[rfn]
        size = s.size or 0
        selected.append(s)
        total_bytes += size

    if not selected:
        print("No matching files found.", file=sys.stderr)
        return 1

    print(f"{len(selected)} file(s), {total_bytes / 1e9:.3f} GB")
    for s in selected:
        print(f"  {s.rfilename}  ({(s.size or 0) / 1e6:.1f} MB)")

    if total_bytes > max_gb * 1e9:
        print(f"Stopping: total size exceeds --max-gb={max_gb}", file=sys.stderr)
        return 1

    # Disk check (only when not dry-run)
    if not dry_run:
        free = free_disk_bytes(out_root if out_root.exists() else Path("."))
        needed = total_bytes * 2.2  # raw + curated + margin
        if free < needed:
            print(
                f"Stopping: free disk {free / 1e9:.1f} GB < estimated need {needed / 1e9:.1f} GB",
                file=sys.stderr,
            )
            return 1

    if dry_run:
        print("Dry-run complete – nothing downloaded.")
        return 0

    if not license_id or accept_license != license_id:
        print(
            "Stopping: read the dataset license, then pass --accept-license "
            f"{license_id or '<id>'} if it permits your use.",
            file=sys.stderr,
        )
        return 1

    manifest_path = out_root / "manifest.json"
    done: dict[str, dict[str, Any]] = {}
    if manifest_path.exists():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (previous["dataset_id"], previous["commit"]) != (dataset, commit):
            print("Stopping: --out holds another dataset or commit; choose a new folder.",
                  file=sys.stderr)
            return 1
        if previous["filters"].get("years", [None, None]) != [min_year, max_year]:
            print("Stopping: --out was built with other years; choose a new folder.",
                  file=sys.stderr)
            return 1
        done = {e["path"]: e for e in previous["files"]}

    # Layout
    raw_root = out_root / "raw" / commit
    curated_root = out_root / "curated"
    schema_dir = out_root / "reports" / "schema"
    raw_root.mkdir(parents=True, exist_ok=True)
    curated_root.mkdir(parents=True, exist_ok=True)
    schema_dir.mkdir(parents=True, exist_ok=True)

    # Download SHA256SUMS if present
    sums_map: dict[str, str] = {}
    if has_sums:
        local_sums = Path(
            hf_hub_download(
                dataset,
                sums_name,
                repo_type="dataset",
                revision=commit,
                local_dir=raw_root,
            )
        )
        sums_map = load_sha256sums(local_sums)
        print(f"Loaded {len(sums_map)} checksums from SHA256SUMS")

    for s in selected:
        rel = s.rfilename
        target = raw_root / rel
        # Resume: skip if already present and (optionally) checksum matches
        if target.exists() and not force:
            checksum = sha256_of(target)
            expected = sums_map.get(rel) or (s.lfs.sha256 if s.lfs else None)
            if expected and checksum == expected:
                print(f"Resume: {rel} already verified – skipping download")
            else:
                print(f"Resume candidate exists but checksum unknown/mismatched – re-download")
                target.unlink(missing_ok=True)

        if not target.exists():
            print(f"Downloading {rel} …")
            local = Path(
                hf_hub_download(
                    dataset,
                    rel,
                    repo_type="dataset",
                    revision=commit,  # pin to exact commit
                    local_dir=raw_root,
                )
            )
            # hf_hub_download may place under raw_root/data/... already
            if local != target and local.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    local.rename(target)
        else:
            local = target

        checksum = sha256_of(local)
        expected = sums_map.get(rel) or (s.lfs.sha256 if getattr(s, "lfs", None) else None)
        verified = False
        if expected:
            if checksum != expected:
                print(f"SHA-256 mismatch for {rel}", file=sys.stderr)
                print(f"  expected {expected}", file=sys.stderr)
                print(f"  got      {checksum}", file=sys.stderr)
                return 1
            verified = True
            print(f"  SHA-256 OK")

        # Determine collection from path
        # data/<collection>/part-…
        parts_path = Path(rel).parts
        collection = parts_path[1] if len(parts_path) >= 3 else DEFAULT_COLLECTION

        key = local.relative_to(out_root).as_posix()
        old = done.get(key)
        if (old and not force and old["sha256"] == checksum
                and all((out_root / o).exists() for o in old["outputs"])):
            print(f"  Already curated – skipping {rel}")
            continue

        result = process_one_file(local, curated_root, collection, schema_dir,
                                  min_year, max_year)

        done[key] = {
            "path": key,
            "outputs": [Path(o).relative_to(out_root).as_posix() for o in result["outputs"]],
            "bytes": local.stat().st_size,
            "sha256": checksum,
            "verified_against_sha256sums": verified,
            "num_rows": result["num_rows"],
            "num_row_groups": result["num_row_groups"],
            "columns": result["columns_kept"],
            "rows_written_curated": result["rows_written"],
            "schema_report": Path(result["schema_report"]).relative_to(out_root).as_posix(),
        }
        # Saved after every file so an interrupted run keeps finished work.
        save_manifest(manifest_path, dataset, commit, license_id, done,
                      [min_year, max_year])

    print(f"Manifest: {manifest_path}")
    return 0


def save_manifest(path: Path, dataset: str, commit: str, license_id: str,
                  done: dict[str, dict[str, Any]], years: list[int | None]) -> None:
    entries = [done[k] for k in sorted(done)]
    write_json(path, {
        "dataset_id": dataset,
        "commit": commit,
        "license": license_id,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": f"https://huggingface.co/datasets/{dataset}/tree/{commit}",
        "filters": {"allowed_columns": ALLOWED_COLUMNS, "years": years},
        "totals": {
            "files": len(entries),
            "bytes_raw": sum(e["bytes"] for e in entries),
            "rows": sum(e["num_rows"] for e in entries),
            "rows_curated": sum(e["rows_written_curated"] for e in entries),
        },
        "files": entries,
    })


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Download & curate Anna's Archive bibliographic METADATA index (metadata only)."
    )
    ap.add_argument("--dataset", default=DEFAULT_DATASET)
    ap.add_argument("--revision", default="main")
    ap.add_argument(
        "--collection",
        action="append",
        dest="collections",
        help="Collection name (default: aarecords). Repeatable.",
    )
    ap.add_argument(
        "--part",
        action="append",
        dest="parts",
        help="Part filename (default: part-00-0000.parquet). Repeatable.",
    )
    ap.add_argument("--out", type=Path, default=Path("data/training-transformers"))
    ap.add_argument("--max-gb", type=float, default=5.0, help="Hard size limit (default 5 GB)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="Re-download even if file exists")
    ap.add_argument("--accept-license", help="License ID you have read and accept")
    ap.add_argument("--min-year", type=int, help="Earliest publication year to keep")
    ap.add_argument("--max-year", type=int, help="Latest publication year to keep, e.g. 1999")
    args = ap.parse_args(argv)

    return download_and_curate(
        dataset=args.dataset,
        revision=args.revision,
        collections=args.collections,
        parts=args.parts,
        out_root=args.out,
        max_gb=args.max_gb,
        dry_run=args.dry_run,
        force=args.force,
        accept_license=args.accept_license,
        min_year=args.min_year,
        max_year=args.max_year,
    )


if __name__ == "__main__":
    sys.exit(main())
