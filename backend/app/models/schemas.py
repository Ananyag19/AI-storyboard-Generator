from pydantic import BaseModel, Field
from typing import Optional


class Scene(BaseModel):
    scene_number: int
    heading: str = ""
    location: str = "Unspecified location"
    time_of_day: str = "Unspecified"
    characters: list[str] = Field(default_factory=list)
    text: str = ""


class Shot(BaseModel):
    scene_number: int
    shot_number: int
    shot_type: str = "Medium Shot"       # e.g. Wide, Medium, Close-up, POV
    camera_angle: str = "Eye Level"      # e.g. Low angle, High angle, Dutch tilt
    camera_movement: str = "Static"      # e.g. Pan, Dolly, Handheld
    description: str = ""
    dialogue: Optional[str] = None
    characters: list[str] = Field(default_factory=list)
    location: str = ""
    duration_seconds: float = 3.0
    image_prompt: str = ""
    image_url: Optional[str] = None
    image_error: Optional[str] = None


class ScriptParseResponse(BaseModel):
    project_id: str
    scene_count: int
    scenes: list[Scene]


class StoryboardRequest(BaseModel):
    script_text: Optional[str] = None
    style: str = "cinematic black and white pencil sketch storyboard art"


class StoryboardResponse(BaseModel):
    project_id: str
    scene_count: int
    shot_count: int
    shots: list[Shot]
    html_path: str
    zip_path: str
