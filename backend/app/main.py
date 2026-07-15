import uuid
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.models.schemas import ScriptParseResponse, StoryboardResponse
from app.utils.file_utils import extract_text
from app.services.script_parser import parse_script
from app.services.shot_planner import plan_shots_for_scenes
from app.services.prompt_generator import attach_prompts
from app.services.storyboard_composer import (
    build_project_dir, generate_all_images, write_metadata_and_html, zip_project,
)

app = FastAPI(title="AI Script-to-Storyboard Tool", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

Path(settings.OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
app.mount("/outputs", StaticFiles(directory=settings.OUTPUT_DIR), name="outputs")


@app.get("/api/health")
async def health():
    return {"status": "ok"}


async def _get_script_text(script_text: str | None, file: UploadFile | None) -> str:
    if file is not None:
        max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
        raw = await file.read()
        if len(raw) > max_bytes:
            raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_MB}MB limit.")
        return extract_text(file.filename, raw)
    if script_text and script_text.strip():
        return script_text
    raise HTTPException(400, "Provide either 'script_text' or a file upload.")


@app.post("/api/parse-script", response_model=ScriptParseResponse)
async def parse_script_endpoint(
    script_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
):
    """Parse a script into scenes (with detected characters/locations) without
    running shot planning or image generation. Useful for previewing/editing
    before committing to the full (slower, LLM+image) pipeline."""
    text = await _get_script_text(script_text, file)
    try:
        scenes = parse_script(text)
    except ValueError as e:
        raise HTTPException(400, str(e))
    project_id = uuid.uuid4().hex[:12]
    return ScriptParseResponse(project_id=project_id, scene_count=len(scenes), scenes=scenes)


@app.post("/api/generate-storyboard", response_model=StoryboardResponse)
async def generate_storyboard_endpoint(
    script_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    style: str = Form(default="cinematic black and white pencil sketch storyboard art"),
):
    """Full pipeline: parse script -> plan shots via LLM -> generate prompts ->
    generate images -> compose HTML storyboard -> zip everything for download.
    LLM provider is chosen automatically (Groq -> Gemini -> Qwen priority,
    based on whichever has an API key configured in .env)."""
    text = await _get_script_text(script_text, file)
    try:
        scenes = parse_script(text)
    except ValueError as e:
        raise HTTPException(400, str(e))

    shots = await plan_shots_for_scenes(scenes)
    if not shots:
        raise HTTPException(500, "Shot planning produced no shots.")
    shots = attach_prompts(shots, style)

    project_id = uuid.uuid4().hex[:12]
    project_dir, images_dir = build_project_dir(project_id)

    await generate_all_images(shots, images_dir)

    html_path = write_metadata_and_html(project_id, project_dir, shots)
    zip_path = zip_project(project_id, project_dir)

    return StoryboardResponse(
        project_id=project_id,
        scene_count=len(scenes),
        shot_count=len(shots),
        shots=shots,
        html_path=f"/outputs/{project_id}/storyboard.html",
        zip_path=f"/api/download/{project_id}",
    )


@app.get("/api/download/{project_id}")
async def download_project(project_id: str):
    zip_path = Path(settings.OUTPUT_DIR) / f"{project_id}.zip"
    if not zip_path.exists():
        raise HTTPException(404, "Project zip not found.")
    return FileResponse(zip_path, filename=f"storyboard_{project_id}.zip", media_type="application/zip")
