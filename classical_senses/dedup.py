"""Conservative duplicate discovery; never merges or deletes source records."""
from __future__ import annotations
import re
import unicodedata
from collections import defaultdict

def normalize_metadata(value: str | None) -> str:
    if not value:
        return ""
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[\w]+", value, flags=re.UNICODE))

def identify_duplicates(books: list[dict]) -> dict:
    """Return exact checksum groups and possible metadata matches for human review."""
    checksums: dict[str, list[str]] = defaultdict(list)
    metadata: dict[tuple[str, str, int | None], list[str]] = defaultdict(list)
    for book in books:
        book_id = book["book_id"]
        checksum = book.get("checksum_sha256")
        if checksum:
            checksums[checksum].append(book_id)
        key = (normalize_metadata(book.get("title")),
               normalize_metadata(book.get("author")),
               book.get("publication_year"))
        if key[0] and key[1]:
            metadata[key].append(book_id)
    exact = [sorted(ids) for ids in checksums.values() if len(ids) > 1]
    exact_ids = {item for group in exact for item in group}
    possible = [sorted(ids) for ids in metadata.values() if len(ids) > 1
                and not set(ids).issubset(exact_ids)]
    return {"exact_checksum_groups": sorted(exact),
            "possible_metadata_groups": sorted(possible),
            "policy": "Discovery only; no automatic merge, deletion, or edition equivalence claim."}
