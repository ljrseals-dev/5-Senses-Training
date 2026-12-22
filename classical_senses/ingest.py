"""Deterministic text ingestion and conservative OCR diagnostics."""
from __future__ import annotations
import hashlib
import re
from pathlib import Path
from .core import BookRecord

HEADING = re.compile(r"^\\s*(?:chapter\\s+[\\wIVXLC-]+[.: -]*.*|[IVXLC]+\\.\\s+.+|[0-9]+[.)]\\s+.+)\\s*$", re.IGNORECASE)
PAGE_MARKER = re.compile(r"\\[(?:page|p\\.)\\s+(\\d+)\\]", re.IGNORECASE)

def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def assess_ocr(text: str) -> dict:
    """Heuristic quality indicators; not a claim of OCR correctness."""
    chars = len(text)
    words = re.findall(r"\\S+", text)
    replacement = text.count("\\ufffd")
    controls = sum(1 for ch in text if ord(ch) < 32 and ch not in "\\n\\r\\t\\f")
    suspicious = sum(1 for word in words if re.search(r"[^\\w’'.,;:!?()\\[\\]—–-]", word, re.UNICODE))
    score = 1.0
    if chars:
        score -= min(0.5, replacement / chars * 20)
        score -= min(0.2, controls / chars * 10)
        score -= min(0.2, suspicious / max(len(words), 1) * 0.5)
    score = round(max(0.0, min(1.0, score)), 3)
    return {"character_count": chars, "word_count": len(words),
            "replacement_character_count": replacement,
            "unexpected_control_character_count": controls,
            "suspicious_token_count": suspicious,
            "heuristic_score": score,
            "assessment": "REVIEW_REQUIRED" if score < 0.95 or replacement or controls else "NO_OBVIOUS_CORRUPTION",
            "limitations": "Heuristic screening only; compare against the scan or authoritative transcription."}

def split_chapters(text: str) -> list[dict]:
    """Split on explicit chapter-like headings; do not invent chapter boundaries."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if HEADING.match(line)]
    if not starts:
        return [{"chapter_id": "front-matter-or-unsegmented", "heading": None,
                 "start_line": 1, "end_line": len(lines), "text": text}]
    result = []
    if starts[0] > 0:
        result.append({"chapter_id": "front-matter", "heading": None,
                       "start_line": 1, "end_line": starts[0],
                       "text": "\\n".join(lines[:starts[0]])})
    for n, start in enumerate(starts):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        result.append({"chapter_id": f"chapter-{len(result)+1:04d}",
                       "heading": lines[start].strip(), "start_line": start + 1,
                       "end_line": end, "text": "\\n".join(lines[start:end])})
    return result

def ingest_text(path: str | Path, book: BookRecord) -> dict:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    return {"book": {**book.to_dict(), "text_path": str(path), "checksum_sha256": sha256_text(text)},
            "ocr_quality": assess_ocr(text), "chapters": split_chapters(text),
            "page_markers": [int(x) for x in PAGE_MARKER.findall(text)],
            "text": text}
