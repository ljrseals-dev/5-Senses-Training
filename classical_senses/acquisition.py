"""Metadata-first Internet Archive discovery and rights-aware local acquisition.

Downloads are for local research/OCR only. Provider accessibility is not a
copyright determination; redistribution remains governed by rights.py.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

IA_SEARCH = "https://archive.org/advancedsearch.php"
IA_METADATA = "https://archive.org/metadata/{identifier}"
IA_DOWNLOAD = "https://archive.org/download/{identifier}/{filename}"

# Original source files and text sidecars. We deliberately exclude executable
# files, archives unrelated to page images, torrents, and opaque binaries.
SUPPORTED_SUFFIXES = (
    ".pdf", ".djvu", ".epub", ".txt", ".xml", ".alto.xml", ".ocr.txt",
    ".abbyy.gz", ".jp2", ".jp2.zip", ".tif", ".tiff", ".jpg", ".jpeg",
    ".png", ".gif", ".bmp", ".webp",
)
IMAGE_SUFFIXES = (".jp2", ".jp2.zip", ".tif", ".tiff", ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")
OCR_SUFFIXES = (".pdf", ".tif", ".tiff", ".jpg", ".jpeg", ".png", ".bmp", ".webp")
TEXT_SUFFIXES = (".txt", ".epub", ".xml", ".alto.xml", ".ocr.txt", ".abbyy.gz")
SEARCH_FIELDS = (
    "identifier", "title", "creator", "date", "year", "publisher", "volume",
    "issue", "description", "language", "mediatype", "collection", "licenseurl",
    "rights", "subject", "contributor",
)


def _json_request(url: str, timeout: int = 30) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": "FiveSensesTrainingCorpus/0.1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return "; ".join(str(v) for v in value if v is not None)
    return str(value)


def _safe_name(value: str) -> str:
    name = Path(value).name
    name = re.sub(r"[^A-Za-z0-9._ -]+", "_", name).strip(" .")
    if not name or name in {".", ".."}:
        raise ValueError("unsafe or empty source filename")
    return name[:240]


def supported_file(name: str) -> bool:
    lower = name.casefold()
    return any(lower.endswith(suffix) for suffix in SUPPORTED_SUFFIXES)


def file_kind(name: str) -> str:
    lower = name.casefold()
    if lower.endswith(OCR_SUFFIXES):
        return "ocr_input"
    if lower.endswith(IMAGE_SUFFIXES):
        return "image_or_page_scan"
    if lower.endswith(TEXT_SUFFIXES):
        return "text_or_structural_sidecar"
    return "document"


def discover(query: str, media_type: str = "texts", rows: int = 50, page: int = 1) -> dict:
    """Search one Internet Archive media type and return source metadata only."""
    if not query.strip():
        raise ValueError("query must not be empty")
    if media_type not in {"texts", "image"}:
        raise ValueError("media_type must be 'texts' or 'image'")
    if not 1 <= rows <= 200 or page < 1:
        raise ValueError("rows must be 1..200 and page must be positive")
    params = [
        ("q", f"({query}) AND mediatype:{media_type}"),
        ("fl[]", "identifier"),
        *[("fl[]", field) for field in SEARCH_FIELDS],
        ("rows", str(rows)), ("page", str(page)), ("output", "json"),
    ]
    url = IA_SEARCH + "?" + urllib.parse.urlencode(params)
    payload = _json_request(url)
    response = payload.get("response", {})
    docs = response.get("docs", [])
    records = []
    for raw in docs:
        identifier = _as_text(raw.get("identifier"))
        if not identifier:
            continue
        records.append({
            "provider": "internet_archive",
            "identifier": identifier,
            "title": _as_text(raw.get("title")),
            "creator": _as_text(raw.get("creator")),
            "publication_date": _as_text(raw.get("date") or raw.get("year")),
            "publisher": _as_text(raw.get("publisher")),
            "volume": _as_text(raw.get("volume")),
            "issue": _as_text(raw.get("issue")),
            "description": _as_text(raw.get("description")),
            "language": _as_text(raw.get("language")),
            "media_type": _as_text(raw.get("mediatype")) or media_type,
            "collections": raw.get("collection", []),
            "license_url": _as_text(raw.get("licenseurl")),
            "rights_statement": _as_text(raw.get("rights")),
            "subjects": raw.get("subject", []),
            "contributors": raw.get("contributor", []),
            "source_uri": f"https://archive.org/details/{urllib.parse.quote(identifier)}",
            "metadata_uri": IA_METADATA.format(identifier=urllib.parse.quote(identifier)),
            "download_status": "DISCOVERED",
            "rights_status": "UNVERIFIED",
        })
    return {
        "schema_version": 1,
        "provider": "internet_archive",
        "query": query,
        "media_type": media_type,
        "page": page,
        "rows_requested": rows,
        "num_found": response.get("numFound", len(records)),
        "results": records,
    }


def discover_all(query: str, media: str = "all", rows: int = 50, page: int = 1) -> dict:
    if media not in {"all", "texts", "image"}:
        raise ValueError("media must be all, texts, or image")
    types = ("texts", "image") if media == "all" else (media,)
    results = []
    for media_type in types:
        results.extend(discover(query, media_type, rows, page)["results"])
    seen = set()
    unique = []
    for record in results:
        key = record["identifier"]
        if key not in seen:
            seen.add(key)
            unique.append(record)
    return {
        "schema_version": 1, "provider": "internet_archive", "query": query,
        "media": media, "results": unique,
        "discovery_counts": {kind: sum(1 for r in results if r["media_type"] == kind) for kind in types},
    }


def get_item_metadata(identifier: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", identifier):
        raise ValueError("invalid Internet Archive identifier")
    return _json_request(IA_METADATA.format(identifier=urllib.parse.quote(identifier)))


def list_downloadable_files(metadata: dict) -> list[dict]:
    """Return public file entries with supported archival/text/image formats."""
    files = []
    for item in metadata.get("files", []):
        name = str(item.get("name", ""))
        if not supported_file(name):
            continue
        if str(item.get("private", "false")).casefold() == "true":
            continue
        if item.get("source") == "original" or item.get("source") == "derivative":
            files.append({
                "name": name,
                "size": int(item["size"]) if str(item.get("size", "")).isdigit() else None,
                "format": item.get("format"),
                "source": item.get("source"),
                "kind": file_kind(name),
            })
    # Prefer direct PDF/text, then source scans, while keeping every supported file.
    def rank(entry: dict) -> tuple[int, str]:
        name = entry["name"].casefold()
        if name.endswith(".pdf"): priority = 0
        elif name.endswith((".txt", ".ocr.txt", ".epub")): priority = 1
        elif name.endswith((".tif", ".tiff", ".jpg", ".jpeg", ".png")): priority = 2
        elif name.endswith((".jp2", ".jp2.zip")): priority = 3
        else: priority = 4
        return priority, name
    return sorted(files, key=rank)


def _download(url: str, destination: Path, max_bytes: int) -> tuple[str, int]:
    request = urllib.request.Request(url, headers={"User-Agent": "FiveSensesTrainingCorpus/0.1"})
    digest = hashlib.sha256()
    total = 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    try:
        with urllib.request.urlopen(request, timeout=60) as response, temporary.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(f"file exceeds configured max_bytes ({max_bytes})")
                digest.update(chunk)
                target.write(chunk)
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return digest.hexdigest(), total


def download_record(record: dict, root: str | Path, max_files: int = 50,
                    max_bytes: int = 1_000_000_000, pause_seconds: float = 0.1) -> dict:
    """Download supported public files for one item and write provenance manifests.

    This is local acquisition, not redistribution approval. Every item remains
    rights-unverified until separately reviewed against its work/edition/scan terms.
    """
    identifier = str(record.get("identifier", ""))
    metadata = get_item_metadata(identifier)
    meta = metadata.get("metadata", {})
    files = list_downloadable_files(metadata)[:max_files]
    item_dir = Path(root) / _safe_name(identifier)
    item_dir.mkdir(parents=True, exist_ok=True)
    (item_dir / "source_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    downloaded, errors = [], []
    for entry in files:
        filename = _safe_name(entry["name"])
        url = IA_DOWNLOAD.format(
            identifier=urllib.parse.quote(identifier),
            filename=urllib.parse.quote(entry["name"], safe="/"),
        )
        try:
            digest, size = _download(url, item_dir / filename, max_bytes)
            downloaded.append({**entry, "local_path": str(item_dir / filename),
                               "sha256": digest, "downloaded_bytes": size,
                               "download_uri": url, "status": "DOWNLOADED"})
            if pause_seconds:
                time.sleep(pause_seconds)
        except (OSError, urllib.error.URLError, ValueError) as exc:
            errors.append({"name": entry["name"], "error": str(exc), "status": "DOWNLOAD_FAILED"})
    result = {
        **record,
        "title": _as_text(meta.get("title")) or record.get("title"),
        "creator": _as_text(meta.get("creator")) or record.get("creator"),
        "publication_date": _as_text(meta.get("date")) or record.get("publication_date"),
        "publisher": _as_text(meta.get("publisher")) or record.get("publisher"),
        "volume": _as_text(meta.get("volume")) or record.get("volume"),
        "issue": _as_text(meta.get("issue")) or record.get("issue"),
        "language": _as_text(meta.get("language")) or record.get("language"),
        "license_url": _as_text(meta.get("licenseurl")) or record.get("license_url"),
        "rights_statement": _as_text(meta.get("rights")) or record.get("rights_statement"),
        "rights_status": "UNVERIFIED",
        "local_item_directory": str(item_dir),
        "downloaded_files": downloaded,
        "download_errors": errors,
        "download_status": "DOWNLOADED" if downloaded else "NO_SUPPORTED_FILES",
        "acquired_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "redistribution_eligible": False,
    }
    (item_dir / "download_manifest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result
