"""
Orchestrates scene splitting + character/location detection into
a clean list of Scene objects ready for shot planning.
"""
from app.models.schemas import Scene
from app.services.scene_detector import split_into_scenes
from app.services.character_detector import detect_characters
from app.services.location_detector import detect_location_ner


def parse_script(raw_text: str) -> list[Scene]:
    if not raw_text or not raw_text.strip():
        raise ValueError("Script text is empty.")

    raw_blocks = split_into_scenes(raw_text)
    scenes: list[Scene] = []

    for i, block in enumerate(raw_blocks, start=1):
        text = block["text"]
        characters = detect_characters(text)

        location = block.get("location", "Unspecified location")
        if location == "Unspecified location":
            location = detect_location_ner(text)

        scenes.append(Scene(
            scene_number=i,
            heading=block.get("heading", f"Scene {i}"),
            location=location,
            time_of_day=block.get("time_of_day", "Unspecified"),
            characters=characters,
            text=text,
        ))

    return scenes
