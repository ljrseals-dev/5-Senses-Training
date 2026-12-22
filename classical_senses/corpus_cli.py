"""CLI for discovery, local downloads, and handoff to the separate OCR repository."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .acquisition import discover_all, download_record, OCR_SUFFIXES
from .core import BookRecord, classify_text
from .ingest import ingest_text


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _download_manifest(manifest: Path, root: Path, max_items: int,
                       max_files: int, max_bytes: int) -> list[dict]:
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    records = payload.get("results", [])
    if len(records) > max_items:
        records = records[:max_items]
    return [download_record(record, root, max_files=max_files, max_bytes=max_bytes)
            for record in records]


def _ingest_text_sidecars(root: Path, output: Path) -> list[dict]:
    """Ingest provider-supplied UTF-8 text sidecars without altering their spelling."""
    results = []
    for source in sorted(p for p in root.rglob("*") if p.is_file()
                         and p.name.casefold().endswith(".txt")
                         and not p.is_symlink() and ".part" not in p.name):
        item_manifest = source.parent / "download_manifest.json"
        metadata = {}
        if item_manifest.is_file():
            try:
                metadata = json.loads(item_manifest.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                metadata = {}
        identifier = str(metadata.get("identifier") or source.parent.name)
        book_id = f"{identifier}:{source.stem}"
        book = BookRecord(
            book_id=book_id,
            title=str(metadata.get("title") or source.stem),
            author=metadata.get("creator"),
            source_institution="Internet Archive" if metadata.get("provider") == "internet_archive" else None,
            source_uri=metadata.get("source_uri"),
            rights_status="UNVERIFIED",
            text_path=str(source),
        )
        payload = ingest_text(source, book)
        payload["classifications"] = []
        for chapter in payload["chapters"]:
            payload["classifications"].extend(c.to_dict() for c in classify_text(
                chapter["text"], book_id, chapter["chapter_id"]))
        destination = output / source.parent.name / f"{source.stem}.ingest.json"
        _write_json(destination, payload)
        results.append({"source_path": str(source), "output_path": str(destination),
                        "book_id": book_id, "chapters": len(payload["chapters"]),
                        "classifications": len(payload["classifications"]),
                        "rights_status": "UNVERIFIED", "status": "TEXT_INGESTED"})
    output.mkdir(parents=True, exist_ok=True)
    (output / "text_ingest_manifest.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return results


def _run_ocr(root: Path, ocr_repo: Path, output: Path, no_chandra: bool,
             requirements: list[str], archive_export: bool, archive_index: Path | None) -> list[dict]:
    runner = ocr_repo / "ocr_pipeline.py"
    if not runner.is_file():
        raise FileNotFoundError(f"OCR checkout must contain ocr_pipeline.py: {ocr_repo}")
    archive_cli = ocr_repo / "archive_cli.py"
    outputs = []
    for source in sorted(p for p in root.rglob("*") if p.is_file()
                         and any(p.name.casefold().endswith(s) for s in OCR_SUFFIXES)
                         and ".part" not in p.name):
        if source.is_symlink() or "ocr_output" in source.parts:
            continue
        doc_out = output / source.parent.name / source.stem
        command = [sys.executable, str(runner), str(source), "--out", str(doc_out),
                   "--requirements", *requirements]
        if no_chandra:
            command.append("--no-chandra")
        proc = subprocess.run(command, cwd=str(ocr_repo), capture_output=True,
                              text=True, check=False)
        entry = {"source_path": str(source), "output_directory": str(doc_out),
                 "command": command, "returncode": proc.returncode,
                 "stdout": proc.stdout, "stderr": proc.stderr,
                 "status": "OCR_COMPLETED" if proc.returncode == 0 else "OCR_FAILED"}
        document_json = doc_out / "document.json"
        if proc.returncode == 0 and archive_cli.is_file() and document_json.is_file():
            if archive_export:
                export_dir = doc_out / "archive_exports"
                export_cmd = [sys.executable, str(archive_cli), "export",
                              str(document_json), "--out", str(export_dir),
                              "--images", str(source.parent)]
                export_proc = subprocess.run(export_cmd, cwd=str(ocr_repo),
                                             capture_output=True, text=True, check=False)
                entry["archive_export"] = {"command": export_cmd,
                    "returncode": export_proc.returncode, "stdout": export_proc.stdout,
                    "stderr": export_proc.stderr,
                    "status": "EXPORTED" if export_proc.returncode == 0 else "EXPORT_FAILED"}
            if archive_index:
                index_cmd = [sys.executable, str(archive_cli), "index",
                             str(document_json), "--db", str(archive_index),
                             "--title", source.stem]
                index_proc = subprocess.run(index_cmd, cwd=str(ocr_repo),
                                            capture_output=True, text=True, check=False)
                entry["archive_index"] = {"command": index_cmd,
                    "returncode": index_proc.returncode, "stdout": index_proc.stdout,
                    "stderr": index_proc.stderr,
                    "status": "INDEXED" if index_proc.returncode == 0 else "INDEX_FAILED"}
        outputs.append(entry)
    output.mkdir(parents=True, exist_ok=True)
    (output / "ocr_handoff_manifest.json").write_text(
        json.dumps(outputs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="five-senses-corpus",
        description="Discover and acquire historical texts, periodicals, and images; hand scans to OCR.")
    sub = parser.add_subparsers(dest="command", required=True)
    discover = sub.add_parser("discover", help="search Internet Archive metadata; downloads nothing")
    discover.add_argument("--query", required=True)
    discover.add_argument("--media", choices=("all", "texts", "image"), default="all")
    discover.add_argument("--rows", type=int, default=50)
    discover.add_argument("--page", type=int, default=1)
    discover.add_argument("--output", type=Path, required=True)

    download = sub.add_parser("download", help="download supported public files from a discovery manifest")
    download.add_argument("manifest", type=Path)
    download.add_argument("--root", type=Path, default=Path("corpus/downloads"))
    download.add_argument("--max-items", type=int, default=25)
    download.add_argument("--max-files", type=int, default=50)
    download.add_argument("--max-bytes", type=int, default=1_000_000_000)
    download.add_argument("--output", type=Path, default=Path("corpus/download_report.json"))

    ocr = sub.add_parser("ocr", help="send downloaded PDF/image files to the separate OCR checkout")
    ocr.add_argument("--root", type=Path, default=Path("corpus/downloads"))
    ocr.add_argument("--ocr-repo", type=Path, required=True)
    ocr.add_argument("--output", type=Path, default=Path("corpus/ocr"))
    ocr.add_argument("--no-chandra", action="store_true")
    ocr.add_argument("--requirements", nargs="*", default=["tables"])
    ocr.add_argument("--archive-export", action="store_true")
    ocr.add_argument("--archive-index", type=Path)

    run = sub.add_parser("run", help="discover, download a bounded set, then hand scans to OCR")
    run.add_argument("--query", required=True)
    run.add_argument("--media", choices=("all", "texts", "image"), default="all")
    run.add_argument("--rows", type=int, default=25)
    run.add_argument("--max-items", type=int, default=25)
    run.add_argument("--max-files", type=int, default=50)
    run.add_argument("--max-bytes", type=int, default=1_000_000_000)
    run.add_argument("--root", type=Path, default=Path("corpus/downloads"))
    run.add_argument("--manifest", type=Path, default=Path("corpus/discovery.json"))
    run.add_argument("--report", type=Path, default=Path("corpus/download_report.json"))
    run.add_argument("--ocr-repo", type=Path, required=True)
    run.add_argument("--ocr-output", type=Path, default=Path("corpus/ocr"))
    run.add_argument("--no-chandra", action="store_true")
    run.add_argument("--requirements", nargs="*", default=["tables"])
    run.add_argument("--archive-export", action="store_true")
    run.add_argument("--archive-index", type=Path)

    args = parser.parse_args(argv)
    if args.command == "discover":
        payload = discover_all(args.query, args.media, args.rows, args.page)
        _write_json(args.output, payload)
        print(f"Discovered {len(payload['results'])} records; metadata saved to {args.output}")
        return 0
    if args.command == "download":
        outcomes = _download_manifest(args.manifest, args.root, args.max_items,
                                      args.max_files, args.max_bytes)
        _write_json(args.output, {"items": outcomes, "downloaded_items": sum(
            item["download_status"] == "DOWNLOADED" for item in outcomes)})
        print(f"Processed {len(outcomes)} items; report saved to {args.output}")
        return 0
    if args.command == "ocr":
        text_results = _ingest_text_sidecars(args.root, args.output / "text")
        outcomes = _run_ocr(args.root, args.ocr_repo, args.output / "scans", args.no_chandra,
                            args.requirements, args.archive_export, args.archive_index)
        print(f"Ingested {len(text_results)} text sidecars; processed {len(outcomes)} OCR inputs")
        return 0
    manifest = discover_all(args.query, args.media, args.rows)
    _write_json(args.manifest, manifest)
    downloads = _download_manifest(args.manifest, args.root, args.max_items,
                                   args.max_files, args.max_bytes)
    _write_json(args.report, {"items": downloads, "downloaded_items": sum(
        item["download_status"] == "DOWNLOADED" for item in downloads)})
    text_results = _ingest_text_sidecars(args.root, args.ocr_output / "text")
    ocr_results = _run_ocr(args.root, args.ocr_repo, args.ocr_output / "scans", args.no_chandra,
                            args.requirements, args.archive_export, args.archive_index)
    print(f"Discovered {len(manifest['results'])}; downloaded {len(downloads)} items; "
          f"text sidecars ingested {len(text_results)}; OCR inputs {len(ocr_results)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
