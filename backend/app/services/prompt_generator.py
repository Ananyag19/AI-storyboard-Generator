"""
Turns a Shot (camera info + description) into a single image-generation prompt.
"""
from app.models.schemas import Shot

DEFAULT_NEGATIVE_PROMPT = (
    "blurry, low quality, extra limbs, deformed hands, text, watermark, signature, "
    "duplicate, disfigured, poorly drawn, jpeg artifacts"
)


def build_image_prompt(shot: Shot, style: str) -> str:
    characters_part = f"featuring {', '.join(shot.characters)}" if shot.characters else ""
    parts = [
        f"{shot.shot_type}, {shot.camera_angle} angle, {shot.camera_movement} camera movement",
        f"at {shot.location}" if shot.location and shot.location != "Unspecified location" else "",
        characters_part,
        shot.description,
        style,
    ]
    prompt = ", ".join(p for p in parts if p)
    return prompt


def attach_prompts(shots: list[Shot], style: str) -> list[Shot]:
    for shot in shots:
        shot.image_prompt = build_image_prompt(shot, style)
    return shots
