"""
Takes the finished list of Shots (with generated images or errors) and:
1. Saves each generated image to disk.
2. Renders a browsable HTML storyboard.
3. Writes a shots.json metadata file.
4. Zips the whole project folder for download.
"""
import json
import shutil
from pathlib import Path

from jinja2 import Template

from app.config import settings
from app.models.schemas import Shot
from app.services.image_gen import generate_image, ImageGenError
from app.services.prompt_generator import DEFAULT_NEGATIVE_PROMPT

HTML_TEMPLATE = Template("""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Storyboard - {{ project_id }}</title>
<style>
  body { font-family: -apple-system, Segoe UI, Roboto, sans-serif; background: #14151a; color: #eee; margin: 0; padding: 32px; }
  h1 { font-weight: 600; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 24px; margin-top: 24px; }
  .card { background: #1e1f26; border-radius: 12px; overflow: hidden; border: 1px solid #2c2d36; }
  .frame { width: 100%; aspect-ratio: 16/9; background: #0e0e12; display: flex; align-items: center; justify-content: center; color: #666; font-size: 13px; text-align: center; padding: 12px; box-sizing: border-box; }
  .frame img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .meta { padding: 14px 16px; }
  .tag { display: inline-block; background: #2c2d36; border-radius: 6px; padding: 2px 8px; font-size: 11px; margin: 2px 4px 2px 0; color: #9fd; }
  .desc { margin: 8px 0 4px; font-size: 14px; line-height: 1.4; }
  .dialogue { font-style: italic; color: #bbb; font-size: 13px; margin-top: 6px; }
  .scene-header { margin-top: 40px; border-bottom: 1px solid #333; padding-bottom: 8px; }
</style>
</head>
<body>
<h1>Storyboard: {{ project_id }}</h1>
<p>{{ shots|length }} shots across {{ scene_count }} scene(s).</p>

{% for scene_num, scene_shots in scenes_grouped %}
  <h2 class="scene-header">Scene {{ scene_num }}</h2>
  <div class="grid">
  {% for shot in scene_shots %}
    <div class="card">
      <div class="frame">
        {% if shot.image_url %}
          <img src="{{ shot.image_url }}" alt="Shot {{ shot.shot_number }}">
        {% else %}
          <span>⚠ Image generation failed:<br>{{ shot.image_error }}</span>
        {% endif %}
      </div>
      <div class="meta">
        <span class="tag">Shot {{ shot.shot_number }}</span>
        <span class="tag">{{ shot.shot_type }}</span>
        <span class="tag">{{ shot.camera_angle }}</span>
        <span class="tag">{{ shot.camera_movement }}</span>
        <span class="tag">{{ shot.duration_seconds }}s</span>
        <div class="desc">{{ shot.description }}</div>
        {% if shot.dialogue %}<div class="dialogue">"{{ shot.dialogue }}"</div>{% endif %}
      </div>
    </div>
  {% endfor %}
  </div>
{% endfor %}
</body>
</html>
""")


async def _generate_and_save_shot_image(shot: Shot, images_dir: Path) -> None:
    try:
        image_bytes = await generate_image(shot.image_prompt, DEFAULT_NEGATIVE_PROMPT)
        filename = f"scene{shot.scene_number}_shot{shot.shot_number}.png"
        (images_dir / filename).write_bytes(image_bytes)
        shot.image_url = f"images/{filename}"
    except ImageGenError as e:
        shot.image_error = str(e)


async def generate_all_images(shots: list[Shot], images_dir: Path) -> None:
    for shot in shots:
        await _generate_and_save_shot_image(shot, images_dir)


def render_html(project_id: str, shots: list[Shot]) -> str:
    grouped: dict[int, list[Shot]] = {}
    for shot in shots:
        grouped.setdefault(shot.scene_number, []).append(shot)
    scenes_grouped = sorted(grouped.items())
    return HTML_TEMPLATE.render(
        project_id=project_id,
        shots=shots,
        scene_count=len(grouped),
        scenes_grouped=scenes_grouped,
    )


def build_project_dir(project_id: str) -> tuple[Path, Path]:
    project_dir = Path(settings.OUTPUT_DIR) / project_id
    images_dir = project_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    return project_dir, images_dir


def write_metadata_and_html(project_id: str, project_dir: Path, shots: list[Shot]) -> Path:
    (project_dir / "shots.json").write_text(
        json.dumps([s.model_dump() for s in shots], indent=2), encoding="utf-8"
    )
    html = render_html(project_id, shots)
    html_path = project_dir / "storyboard.html"
    html_path.write_text(html, encoding="utf-8")
    return html_path


def zip_project(project_id: str, project_dir: Path) -> Path:
    zip_base = Path(settings.OUTPUT_DIR) / project_id
    zip_path = shutil.make_archive(str(zip_base), "zip", root_dir=project_dir)
    return Path(zip_path)
