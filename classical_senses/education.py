"""Source-traceable educational output helpers."""
from __future__ import annotations

def lesson_from_passages(title: str, passages: list[dict], learning_objective: str) -> dict:
    """Build a citation-bearing lesson outline without generating unsupported facts."""
    sources = []
    for item in passages:
        citation = item.get("citation") or {}
        if not citation.get("book_id") or not citation.get("passage_id"):
            raise ValueError("Every educational passage requires book_id and passage_id citation.")
        sources.append({"book_id": citation["book_id"], "passage_id": citation["passage_id"],
                        "page": citation.get("page"), "chapter": citation.get("chapter"),
                        "quoted_text": item["text"]})
    return {"title": title, "learning_objective": learning_objective,
            "historical_source_passages": sources,
            "modern_explanation": None,
            "questions": [],
            "generation_note": "Source assembly only. Add modern explanations and questions only with separately reviewed evidence."}
