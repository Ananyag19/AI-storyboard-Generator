"""
Character detection.

Two strategies, combined:
1. Screenplay convention: a short ALL-CAPS line (optionally with a
   parenthetical like "(V.O.)" or "(CONT'D)") immediately preceding a
   block of dialogue is treated as a character cue.
2. spaCy NER (PERSON entities) as a fallback/supplement for scripts
   that aren't in strict screenplay format (e.g. plain prose video scripts).
"""
import re

_CUE_RE = re.compile(r"^([A-Z][A-Z0-9 .\-']{1,30})(\s*\([^)]*\))?$")
_JUNK_WORDS = {"INT", "EXT", "CUT TO", "FADE IN", "FADE OUT", "THE END", "CONTINUED"}

_nlp = None


def _get_nlp():
    global _nlp
    if _nlp is None:
        try:
            import spacy
            _nlp = spacy.load("en_core_web_sm")
        except Exception:
            _nlp = False  # mark as unavailable, don't retry every call
    return _nlp


def detect_characters_screenplay(scene_lines: list[str]) -> list[str]:
    characters = []
    for i, line in enumerate(scene_lines):
        stripped = line.strip()
        if not stripped or len(stripped) > 35:
            continue
        match = _CUE_RE.match(stripped)
        if not match:
            continue
        name = match.group(1).strip()
        if name in _JUNK_WORDS or any(j in name for j in _JUNK_WORDS):
            continue
        # Require a following non-empty line (the dialogue) to reduce false positives
        if i + 1 < len(scene_lines) and scene_lines[i + 1].strip():
            characters.append(name.title())
    return characters


def detect_characters_ner(text: str) -> list[str]:
    nlp = _get_nlp()
    if not nlp:
        return []
    doc = nlp(text[:20000])  # cap length for performance
    names = {ent.text.strip().title() for ent in doc.ents if ent.label_ == "PERSON"}
    return sorted(names)


def detect_characters(scene_text: str) -> list[str]:
    lines = scene_text.split("\n")
    screenplay_hits = detect_characters_screenplay(lines)
    combined = list(dict.fromkeys(screenplay_hits))  # de-dup, preserve order
    if not combined:
        combined = detect_characters_ner(scene_text)
    return combined[:12]  # sane cap
