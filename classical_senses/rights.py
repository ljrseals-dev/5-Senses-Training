"""Rights-aware export policy. Unknown or unverified rights never pass by default."""
from __future__ import annotations

APPROVED_EXPORT_STATUSES = {"PUBLIC_DOMAIN_VERIFIED", "LICENSED_FOR_EXPORT"}

def is_export_eligible(book: dict) -> bool:
    return book.get("rights_status") in APPROVED_EXPORT_STATUSES

def filter_export_records(records: list[dict]) -> tuple[list[dict], list[dict]]:
    approved, excluded = [], []
    for record in records:
        (approved if is_export_eligible(record.get("book", record)) else excluded).append(record)
    return approved, excluded
