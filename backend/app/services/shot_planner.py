"""
Uses an LLM to break each Scene into a shot list: shot type, camera
angle/movement, dialogue snippet, estimated duration, and a ready-to-use
image generation prompt for the storyboard frame.
"""
import json
import re

from app.models.schemas import Scene, Shot
from app.services.llm_providers import generate_with_fallback, LLMError

SYSTEM_PROMPT = """You are a professional film/video director and storyboard artist.
Given a scene from a script, break it down into a shot list. For each shot, decide:
- shot_type: one of Extreme Wide Shot, Wide Shot, Full Shot, Medium Shot, Medium Close-Up,
  Close-Up, Extreme Close-Up, Over-the-Shoulder, POV, Two-Shot, Insert
- camera_angle: one of Eye Level, Low Angle, High Angle, Bird's Eye, Dutch Tilt, Overhead
- camera_movement: one of Static, Pan, Tilt, Dolly, Tracking, Handheld, Zoom, Crane
- a short visual description of what's happening in frame
- any dialogue spoken during the shot (or null)
- an estimated duration in seconds (realistic for the action, typically 2-8s)

Respond with ONLY a JSON array, no prose, no markdown fences. Each element:
{"shot_type": "...", "camera_angle": "...", "camera_movement": "...",
 "description": "...", "dialogue": "..." or null, "duration_seconds": number}

Produce between 2 and 6 shots depending on scene complexity/length. Keep descriptions concise
(under 30 words) and visually concrete so they can be turned into an image generation prompt.
"""


def _extract_json_array(raw: str) -> list[dict]:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned.strip())
    cleaned = re.sub(r"```$", "", cleaned.strip())
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\[.*\]", cleaned, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError(f"Could not parse JSON shot list from LLM output: {raw[:300]}")


def _fallback_single_shot(scene: Scene) -> list[dict]:
    """Used if the LLM call fails outright, so the pipeline still produces something."""
    return [{
        "shot_type": "Medium Shot",
        "camera_angle": "Eye Level",
        "camera_movement": "Static",
        "description": scene.text[:150] or scene.heading,
        "dialogue": None,
        "duration_seconds": 4.0,
    }]


async def plan_shots_for_scene(scene: Scene) -> list[Shot]:
    user_prompt = (
        f"Scene heading: {scene.heading}\n"
        f"Location: {scene.location}\n"
        f"Time of day: {scene.time_of_day}\n"
        f"Characters present: {', '.join(scene.characters) or 'None specified'}\n\n"
        f"Scene content:\n{scene.text}\n"
    )

    try:
        raw = await generate_with_fallback(SYSTEM_PROMPT, user_prompt)
        raw_shots = _extract_json_array(raw)
    except (LLMError, ValueError, json.JSONDecodeError):
        raw_shots = _fallback_single_shot(scene)

    shots: list[Shot] = []
    for i, item in enumerate(raw_shots, start=1):
        shots.append(Shot(
            scene_number=scene.scene_number,
            shot_number=i,
            shot_type=item.get("shot_type", "Medium Shot"),
            camera_angle=item.get("camera_angle", "Eye Level"),
            camera_movement=item.get("camera_movement", "Static"),
            description=item.get("description", ""),
            dialogue=item.get("dialogue"),
            characters=scene.characters,
            location=scene.location,
            duration_seconds=float(item.get("duration_seconds", 3.0) or 3.0),
        ))
    return shots


async def plan_shots_for_scenes(scenes: list[Scene]) -> list[Shot]:
    all_shots: list[Shot] = []
    for scene in scenes:
        scene_shots = await plan_shots_for_scene(scene)
        all_shots.extend(scene_shots)
    return all_shots
