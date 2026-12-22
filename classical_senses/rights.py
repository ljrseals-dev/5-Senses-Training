"""Evidence-backed rights provenance and conservative export policy."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field

CLEAR_WORK_RIGHTS = {"PUBLIC_DOMAIN_VERIFIED", "LICENSED_FOR_EXPORT"}
CLEAR_DERIVED_RIGHTS = {"PUBLIC_DOMAIN_VERIFIED", "LICENSED_FOR_EXPORT", "NOT_APPLICABLE"}

@dataclass(frozen=True)
class RightsProvenance:
    """Separate rights determinations; no date-only public-domain inference."""
    underlying_work_status: str = "UNVERIFIED"
    modern_edition_status: str = "UNVERIFIED"
    translation_status: str = "UNVERIFIED"
    digitized_scan_status: str = "UNVERIFIED"
    ocr_output_status: str = "UNVERIFIED"
    hosting_terms_status: str = "UNVERIFIED"
    redistribution_permission: str = "UNVERIFIED"
    evidence: tuple[dict, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["evidence"] = list(self.evidence)
        return data

def is_export_eligible(book: dict) -> bool:
    """Fail closed unless every applicable layer and redistribution right is evidenced."""
    rights = book.get("rights")
    if not isinstance(rights, dict):
        return False
    if rights.get("underlying_work_status") not in CLEAR_WORK_RIGHTS:
        return False
    for key in ("modern_edition_status", "translation_status", "digitized_scan_status", "ocr_output_status"):
        if rights.get(key) not in CLEAR_DERIVED_RIGHTS:
            return False
    if rights.get("hosting_terms_status") != "CLEARED":
        return False
    if rights.get("redistribution_permission") != "ALLOWED":
        return False
    evidence = rights.get("evidence")
    return bool(evidence) and all(
        isinstance(item, dict) and item.get("source_uri") and item.get("scope")
        for item in evidence
    )

def filter_export_records(records: list[dict]) -> tuple[list[dict], list[dict]]:
    approved, excluded = [], []
    for record in records:
        book = record.get("book", record)
        (approved if is_export_eligible(book) else excluded).append(record)
    return approved, excluded
