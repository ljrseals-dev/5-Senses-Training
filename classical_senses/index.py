"""SQLite full-text index for bibliographic records and passage text."""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path

def connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(str(path))
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS books (
      book_id TEXT PRIMARY KEY, title TEXT NOT NULL, author TEXT, publication_year INTEGER,
      edition TEXT, language TEXT, source_institution TEXT, source_uri TEXT,
      rights_status TEXT NOT NULL, text_path TEXT, checksum_sha256 TEXT);
    CREATE TABLE IF NOT EXISTS passages (
      passage_id TEXT PRIMARY KEY, book_id TEXT NOT NULL REFERENCES books(book_id),
      chapter_id TEXT, heading TEXT, page_number INTEGER, text TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS classifications (
      classification_id INTEGER PRIMARY KEY, book_id TEXT NOT NULL REFERENCES books(book_id),
      passage_id TEXT NOT NULL REFERENCES passages(passage_id), sense TEXT NOT NULL,
      subject_category TEXT NOT NULL, method TEXT NOT NULL, confidence REAL NOT NULL,
      supporting_evidence TEXT NOT NULL, review_status TEXT NOT NULL,
      UNIQUE(book_id, passage_id, sense, method));
    CREATE VIRTUAL TABLE IF NOT EXISTS passage_search USING fts5(
      passage_id UNINDEXED, book_id UNINDEXED, text, tokenize='unicode61');
    """)
    return db

def add_book(db: sqlite3.Connection, book: dict) -> None:
    fields = ("book_id","title","author","publication_year","edition","language",
              "source_institution","source_uri","rights_status","text_path","checksum_sha256")
    db.execute("INSERT OR REPLACE INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?)",
               tuple(book.get(k) for k in fields))

def add_passage(db: sqlite3.Connection, passage: dict, classifications: list[dict] | None = None) -> None:
    db.execute("INSERT OR REPLACE INTO passages VALUES (?,?,?,?,?,?)",
      (passage["passage_id"], passage["book_id"], passage.get("chapter_id"),
       passage.get("heading"), passage.get("page_number"), passage["text"]))
    db.execute("DELETE FROM passage_search WHERE passage_id=?", (passage["passage_id"],))
    db.execute("INSERT INTO passage_search VALUES (?,?,?)",
      (passage["passage_id"], passage["book_id"], passage["text"]))
    for item in classifications or []:
        db.execute("""INSERT OR REPLACE INTO classifications
          (book_id,passage_id,sense,subject_category,method,confidence,supporting_evidence,review_status)
          VALUES (?,?,?,?,?,?,?,?)""",
          (item["book_id"], item["passage_id"], item["sense"], item["subject_category"],
           item["method"], item["confidence"], json.dumps(item["supporting_evidence"], ensure_ascii=False),
           item["review_status"]))

def search(db: sqlite3.Connection, query: str, sense: str | None = None) -> list[dict]:
    sql = """SELECT p.passage_id,p.book_id,p.chapter_id,p.heading,p.page_number,
                    snippet(passage_search,2,'[',']','…',12) AS excerpt,
                    b.title,b.author,b.publication_year,b.rights_status
             FROM passage_search JOIN passages p ON p.passage_id=passage_search.passage_id
             JOIN books b ON b.book_id=p.book_id WHERE passage_search MATCH ?"""
    args: list = [query]
    if sense:
        sql += " AND EXISTS (SELECT 1 FROM classifications c WHERE c.passage_id=p.passage_id AND c.sense=?)"
        args.append(sense)
    sql += " ORDER BY b.title,p.chapter_id,p.passage_id"
    return [dict(row) for row in db.execute(sql, args)]
