"""
Location detection.

Primary source: the screenplay slugline (INT./EXT. LOCATION - TIME).
Fallback: spaCy NER (GPE / LOC / FAC entities) for non-screenplay text.
"""
import re

_SLUGLINE_RE = re.compile(
    r"^(INT|EXT|INT\.?/EXT|I/E)[\.\s]+(.+?)(?:\s*[-–—]\s*([A-Za-z ]+))?$",
    re.IGNORECASE,
)

_nlp = None


def _get_nlp():
    global _nlp
    if _nlp is None:
        try:
            import spacy
            _nlp = spacy.load("en_core_web_sm")
        except Exception:
            _nlp = False
    return _nlp


def parse_slugline(line: str) -> tuple[str, str, str] | None:
    """Return (heading, location, time_of_day) if line is a slugline, else None."""
    stripped = line.strip()
    match = _SLUGLINE_RE.match(stripped)
    if not match:
        return None
    location = (match.group(2) or "Unspecified location").strip().title()
    time_of_day = (match.group(3) or "Unspecified").strip().title()
    return stripped, location, time_of_day


def detect_location_ner(text: str) -> str:
    nlp = _get_nlp()
    if not nlp:
        return "Unspecified location"
    doc = nlp(text[:5000])
    for ent in doc.ents:
        if ent.label_ in ("GPE", "LOC", "FAC"):
            return ent.text.strip().title()
    return "Unspecified location"
