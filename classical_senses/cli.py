"""Command-line interface for classical five-senses book processing."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from .core import BookRecord, classify_text
from .ingest import ingest_text
from .index import connect, add_book, add_passage, search

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="five-senses")
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest", help="ingest UTF-8 text and emit metadata/OCR report")
    ingest.add_argument("text_file", type=Path)
    ingest.add_argument("--book-id", required=True)
    ingest.add_argument("--title", required=True)
    ingest.add_argument("--author")
    ingest.add_argument("--year", type=int)
    ingest.add_argument("--edition")
    ingest.add_argument("--language")
    ingest.add_argument("--source-institution")
    ingest.add_argument("--source-uri")
    ingest.add_argument("--rights-status", default="UNVERIFIED")
    ingest.add_argument("--output", type=Path, required=True)
    index = sub.add_parser("index", help="add an ingest JSON record to a SQLite/FTS5 index")
    index.add_argument("ingest_json", type=Path)
    index.add_argument("--database", type=Path, required=True)
    query = sub.add_parser("search", help="search an existing SQLite corpus index")
    query.add_argument("database", type=Path)
    query.add_argument("query")
    query.add_argument("--sense", choices=("sight","hearing","smell","taste","touch"))
    args = parser.parse_args(argv)
    if args.command == "ingest":
        book = BookRecord(args.book_id,args.title,args.author,args.year,args.edition,args.language,
                          args.source_institution,args.source_uri,args.rights_status,str(args.text_file))
        result = ingest_text(args.text_file, book)
        result["classifications"] = []
        for chapter in result["chapters"]:
            result["classifications"].extend(c.to_dict() for c in classify_text(
                chapter["text"], args.book_id, chapter["chapter_id"]))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(f"Wrote {args.output}; chapters={len(result['chapters'])}; classifications={len(result['classifications'])}")
        return 0
    if args.command == "index":
        payload = json.loads(args.ingest_json.read_text(encoding="utf-8"))
        db = connect(args.database)
        try:
            add_book(db, payload["book"])
            labels = {}
            for item in payload.get("classifications", []):
                labels.setdefault(item["passage_id"], []).append(item)
            for chapter in payload["chapters"]:
                add_passage(db, {"passage_id":chapter["chapter_id"],"book_id":payload["book"]["book_id"],
                    "chapter_id":chapter["chapter_id"],"heading":chapter.get("heading"),"text":chapter["text"]},
                    labels.get(chapter["chapter_id"], []))
            db.commit()
        finally:
            db.close()
        print(f"Indexed {len(payload['chapters'])} passages from {payload['book']['book_id']}")
        return 0
    db = connect(args.database)
    try:
        for row in search(db,args.query,args.sense): print(json.dumps(row,ensure_ascii=False))
    finally:
        db.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
