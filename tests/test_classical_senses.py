import json
from pathlib import Path

import pytest

from classical_senses.core import SENSES, ReviewStatus, classify_text
from classical_senses.education import lesson_from_passages
from classical_senses.ingest import assess_ocr, ingest_text, split_chapters
from classical_senses.rights import filter_export_records
from classical_senses.index import connect, add_book, add_passage, search
from classical_senses.core import BookRecord


def test_five_domains_and_multilabel_classification():
    assert SENSES == ("sight", "hearing", "smell", "taste", "touch")
    text = "The cook observed the colour of herbs, smelled their aroma, tasted the broth, and touched its rough texture."
    found = classify_text(text, "b1", "p1")
    senses = {item.sense for item in found}
    assert {"sight", "smell", "taste", "touch"} <= senses
    assert all(item.review_status == ReviewStatus.REVIEW_REQUIRED.value for item in found)
    assert all(0.0 <= item.confidence <= 1.0 for item in found)


def test_historical_spelling_is_preserved_and_chapters_are_explicit(tmp_path):
    text = "CHAPTER I. Of the Colour\nThe odour of the floure was sweet.\n\nCHAPTER II. Of the Table\nTaste and touch."
    path = tmp_path / "book.txt"
    path.write_text(text, encoding="utf-8")
    book = BookRecord("b2", "A Book", publication_year=1810)
    result = ingest_text(path, book)
    assert result["text"] == text
    assert "floure" in result["text"]
    assert len(result["chapters"]) == 2
    assert result["chapters"][0]["heading"] == "CHAPTER I. Of the Colour"


def test_ocr_corruption_signals():
    clean = assess_ocr("The quick brown fox reads an old book.")
    damaged = assess_ocr("Th\ufffere\x01 is a br0k\ufffdn transcription.")
    assert clean["replacement_character_count"] == 0
    assert damaged["replacement_character_count"] == 2
    assert damaged["unexpected_control_character_count"] == 1
    assert damaged["assessment"] == "REVIEW_REQUIRED"


def test_unsegmented_text_does_not_invent_chapters():
    chapters = split_chapters("A continuous text without a heading.")
    assert len(chapters) == 1
    assert chapters[0]["chapter_id"] == "front-matter-or-unsegmented"


def test_rights_filter_excludes_unverified():
    records = [{"book":{"book_id":"a","rights_status":"UNVERIFIED"}},
               {"book":{"book_id":"b","rights_status":"PUBLIC_DOMAIN_VERIFIED"}}]
    approved, excluded = filter_export_records(records)
    assert [r["book"]["book_id"] for r in approved] == ["b"]
    assert [r["book"]["book_id"] for r in excluded] == ["a"]


def test_educational_output_requires_source_citations():
    with pytest.raises(ValueError):
        lesson_from_passages("Lesson", [{"text":"A quote"}], "Read carefully")
    lesson = lesson_from_passages("Lesson", [{"text":"Original text", "citation":{"book_id":"b","passage_id":"p","page":4}}], "Identify sensory language")
    assert lesson["historical_source_passages"][0]["page"] == 4
    assert lesson["modern_explanation"] is None


def test_sqlite_full_text_cross_domain_index(tmp_path):
    db = connect(tmp_path / "index.sqlite")
    book = BookRecord("b3", "Herbal Cookery", "A. Author", 1890, rights_status="UNVERIFIED").to_dict()
    add_book(db, book)
    passage = {"passage_id":"p3","book_id":"b3","chapter_id":"ch1","heading":"Herbs","text":"Aromatic herbs flavour the broth."}
    labels = [c.to_dict() for c in classify_text(passage["text"], "b3", "p3")]
    add_passage(db, passage, labels)
    db.commit()
    results = search(db, 'aromatic')
    assert results and results[0]["book_id"] == "b3"
    assert results[0]["rights_status"] == "UNVERIFIED"
    db.close()
