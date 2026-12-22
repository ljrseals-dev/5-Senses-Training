"""Evidence-led, multi-label classification for the classical five senses.

Lexical matches are discovery signals, never historical fact verification. Automated
classifications remain REVIEW_REQUIRED until a human reviewer approves them.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from enum import Enum
import re

SENSES = ("sight", "hearing", "smell", "taste", "touch")

# Conservative seed vocabulary. Extend only with documented, reviewable terms.
VOCABULARY = {
    "sight": ("sight", "vision", "visual", "see", "seeing", "eye", "eyes", "light", "optics", "colour", "color", "observe", "observed", "observation", "drawing", "astronomy", "geography", "telescope", "microscope", "lens"),
    "hearing": ("hearing", "sound", "acoustic", "music", "musical", "listen", "listening", "ear", "ears", "speech", "voice", "bell", "clock", "signal", "instrument", "melody", "noise"),
    "smell": ("smell", "smelled", "smelt", "scent", "odour", "odor", "fragrance", "perfume", "aroma", "olfactory", "flower", "botanical", "spice", "aromatic", "incense", "apothecary"),
    "taste": ("taste", "tasted", "tasting", "flavour", "flavor", "palate", "savory", "savoury", "sweet", "bitter", "sour", "cook", "cooking", "recipe", "ingredient", "culinary", "food", "dining", "preserve"),
    "touch": ("touch", "tactile", "texture", "temperature", "warm", "cold", "rough", "smooth", "fabric", "textile", "cloth", "material", "craft", "tool", "pressure", "surface", "sensation"),
}

class ReviewStatus(str, Enum):
    APPROVED = "APPROVED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    REJECTED = "REJECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"

@dataclass(frozen=True)
class Classification:
    book_id: str
    passage_id: str
    sense: str
    subject_category: str
    method: str
    confidence: float
    supporting_evidence: tuple[str, ...]
    review_status: str = ReviewStatus.REVIEW_REQUIRED.value

    def to_dict(self) -> dict:
        data = asdict(self)
        data["supporting_evidence"] = list(self.supporting_evidence)
        return data

@dataclass(frozen=True)
class BookRecord:
    book_id: str
    title: str
    author: str | None = None
    publication_year: int | None = None
    edition: str | None = None
    language: str | None = None
    source_institution: str | None = None
    source_uri: str | None = None
    rights_status: str = "UNVERIFIED"
    text_path: str | None = None
    checksum_sha256: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

_WORD_RE = re.compile(r"[\w’'-]+", re.UNICODE)

def classify_text(text: str, book_id: str, passage_id: str,
                  subject_categories: dict[str, str] | None = None,
                  min_confidence: float = 0.20) -> list[Classification]:
    """Return zero or more sense labels; confidence is a heuristic, not probability.

    Each emitted label retains its exact lexical evidence and stays REVIEW_REQUIRED.
    No label is auto-approved, and no historical spelling in the source is changed.
    """
    if not 0.0 <= min_confidence <= 0.95:
        raise ValueError("min_confidence must be between 0.0 and 0.95")
    tokens = [w.casefold().strip("’-") for w in _WORD_RE.findall(text)]
    results: list[Classification] = []
    for sense, terms in VOCABULARY.items():
        termset = set(terms)
        unique = tuple(dict.fromkeys(word for word in tokens if word in termset))
        score = min(0.95, round(len(unique) / 5.0, 2))
        if score >= min_confidence and unique:
            results.append(Classification(
                book_id=book_id, passage_id=passage_id, sense=sense,
                subject_category=(subject_categories or {}).get(sense, "general"),
                method="lexical_seed_v1", confidence=score,
                supporting_evidence=unique,
                review_status=ReviewStatus.REVIEW_REQUIRED.value,
            ))
    return results
