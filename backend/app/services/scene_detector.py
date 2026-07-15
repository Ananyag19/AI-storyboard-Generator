"""
Splits raw script text into a list of raw scene blocks.

Supports:
- Screenplay format: splits on INT./EXT. sluglines.
- "Scene N" / "SCENE N:" style markers, common in video scripts.
- Plain prose video scripts with no explicit markers: falls back to
  splitting on blank-line paragraph breaks, then greedily grouping
  paragraphs into scene-sized chunks.
"""
import re

from app.services.location_detector import parse_slugline

_SCENE_MARKER_RE = re.compile(r"^\s*(SCENE\s+\d+|Scene\s+\d+)\s*[:\-]?\s*(.*)$", re.IGNORECASE)

TARGET_WORDS_PER_FALLBACK_SCENE = 120


def split_screenplay(lines: list[str]) -> list[dict] | None:
    """Split on INT./EXT. sluglines. Returns None if no sluglines found."""
    indices = []
    for i, line in enumerate(lines):
        if parse_slugline(line):
            indices.append(i)
    if not indices:
        return None

    blocks = []
    for idx, start in enumerate(indices):
        end = indices[idx + 1] if idx + 1 < len(indices) else len(lines)
        heading, location, time_of_day = parse_slugline(lines[start])
        block_lines = lines[start + 1:end]
        blocks.append({
            "heading": heading,
            "location": location,
            "time_of_day": time_of_day,
            "text": "\n".join(block_lines).strip(),
        })
    return blocks


def split_scene_markers(lines: list[str]) -> list[dict] | None:
    """Split on explicit 'Scene N' markers used in many non-screenplay video scripts."""
    indices = []
    headers = []
    for i, line in enumerate(lines):
        match = _SCENE_MARKER_RE.match(line)
        if match:
            indices.append(i)
            headers.append(line.strip())
    if not indices:
        return None

    blocks = []
    for idx, start in enumerate(indices):
        end = indices[idx + 1] if idx + 1 < len(indices) else len(lines)
        block_lines = lines[start + 1:end]
        blocks.append({
            "heading": headers[idx],
            "location": "Unspecified location",
            "time_of_day": "Unspecified",
            "text": "\n".join(block_lines).strip(),
        })
    return blocks


def split_fallback_paragraphs(raw_text: str) -> list[dict]:
    """No structure detected: group paragraphs into scene-sized chunks by word count."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", raw_text) if p.strip()]
    if not paragraphs:
        paragraphs = [raw_text.strip()]

    blocks = []
    current_words: list[str] = []
    current_paragraphs: list[str] = []

    def flush():
        if current_paragraphs:
            blocks.append({
                "heading": f"Scene {len(blocks) + 1}",
                "location": "Unspecified location",
                "time_of_day": "Unspecified",
                "text": "\n\n".join(current_paragraphs).strip(),
            })

    for para in paragraphs:
        current_paragraphs.append(para)
        current_words.extend(para.split())
        if len(current_words) >= TARGET_WORDS_PER_FALLBACK_SCENE:
            flush()
            current_paragraphs = []
            current_words = []
    flush()  # trailing partial scene

    return blocks or [{
        "heading": "Scene 1",
        "location": "Unspecified location",
        "time_of_day": "Unspecified",
        "text": raw_text.strip(),
    }]


def split_into_scenes(raw_text: str) -> list[dict]:
    """Try screenplay sluglines, then 'Scene N' markers, then fall back to paragraph grouping."""
    lines = raw_text.split("\n")

    blocks = split_screenplay(lines)
    if blocks:
        return blocks

    blocks = split_scene_markers(lines)
    if blocks:
        return blocks

    return split_fallback_paragraphs(raw_text)
