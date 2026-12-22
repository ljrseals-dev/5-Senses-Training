#!/usr/bin/env python3
"""Download Parquet files from a public Hugging Face dataset, inspect them,
and write a manifest.

    pip install huggingface_hub pyarrow
    python hf_fetch.py                        # Simple English Wikipedia
    python hf_fetch.py --prefix 20231101.fr --max-files 2
    python hf_fetch.py --dry-run              # list files, download nothing

Layout:
    <out>/<org>__<name>/<commit>/
        raw/        downloaded files, same paths as on the Hub
        schema/     one JSON schema report per Parquet file
        manifest.json
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import HfApi, hf_hub_download

OPEN_LICENSES = {
    "cc0-1.0", "cc-by-3.0", "cc-by-4.0", "cc-by-sa-3.0", "cc-by-sa-4.0",
    "gfdl", "apache-2.0", "mit", "odc-by", "odbl", "pddl",
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def licenses_of(info) -> list[str]:
    value = info.card_data.get("license") if info.card_data else None
    if not value:
        return []
    return [value] if isinstance(value, str) else list(value)


def inspect_parquet(path: Path) -> dict:
    """Read the footer only, so large files are not loaded into memory."""
    parquet = pq.ParquetFile(path)
    meta = parquet.metadata
    return {
        "num_rows": meta.num_rows,
        "num_row_groups": meta.num_row_groups,
        "created_by": meta.created_by,
        "columns": [
            {"name": f.name, "type": str(f.type), "nullable": f.nullable}
            for f in parquet.schema_arrow
        ],
    }


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default="wikimedia/wikipedia")
    ap.add_argument("--prefix", default="20231101.simple",
                    help="folder inside the repo; '' for the whole repo")
    ap.add_argument("--revision", default="main")
    ap.add_argument("--out", type=Path, default=Path("data"))
    ap.add_argument("--max-files", type=int, default=1)
    ap.add_argument("--max-gb", type=float, default=2.0)
    ap.add_argument("--allow-unlisted-license", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    info = HfApi().dataset_info(args.repo, revision=args.revision,
                                files_metadata=True)

    licenses = licenses_of(info)
    is_open = bool(licenses) and all(x in OPEN_LICENSES for x in licenses)
    if not is_open and not args.allow_unlisted_license:
        print(f"Stopping: license {licenses or 'not declared'} is not on the "
              "allow list. Read the dataset card first.", file=sys.stderr)
        return 1

    prefix = args.prefix.strip("/")
    files = sorted(
        (s for s in info.siblings
         if s.rfilename.endswith(".parquet")
         and (not prefix or s.rfilename.startswith(prefix + "/"))),
        key=lambda s: s.rfilename,
    )[: max(args.max_files, 0)]
    if not files:
        print("No Parquet files matched. Check --prefix.", file=sys.stderr)
        return 1

    total = sum(s.size or 0 for s in files)
    print(f"{len(files)} file(s), {total / 1e9:.2f} GB, license {licenses}")
    for s in files:
        print(f"  {s.rfilename}")
    if total > args.max_gb * 1e9:
        print("Stopping: over --max-gb.", file=sys.stderr)
        return 1
    if args.dry_run:
        return 0

    root = args.out / args.repo.replace("/", "__") / info.sha
    raw = root / "raw"
    entries = []
    for s in files:
        # Pin to the commit hash so every file comes from the same snapshot.
        local = Path(hf_hub_download(args.repo, s.rfilename, repo_type="dataset",
                                     revision=info.sha, local_dir=raw))
        checksum = sha256_of(local)
        expected = s.lfs.sha256 if s.lfs else None
        if expected and checksum != expected:
            print(f"Checksum mismatch: {local}", file=sys.stderr)
            return 1

        report = inspect_parquet(local)
        schema_path = root / "schema" / (s.rfilename + ".json")
        write_json(schema_path, report)
        entries.append({
            "path": local.relative_to(root).as_posix(),
            "schema": schema_path.relative_to(root).as_posix(),
            "bytes": local.stat().st_size,
            "sha256": checksum,
            "verified_against_hub": expected is not None,
            "num_rows": report["num_rows"],
        })
        cols = ", ".join(f"{c['name']}:{c['type']}" for c in report["columns"])
        print(f"{s.rfilename}: {report['num_rows']:,} rows [{cols}]")

    write_json(root / "manifest.json", {
        "dataset": args.repo,
        "commit": info.sha,
        "prefix": prefix,
        "licenses": licenses,
        "source": f"https://huggingface.co/datasets/{args.repo}",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "total_rows": sum(e["num_rows"] for e in entries),
        "total_bytes": sum(e["bytes"] for e in entries),
        "files": entries,
    })
    print(f"Manifest: {root / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
