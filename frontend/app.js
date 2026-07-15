const API_BASE = "http://localhost:8000";

const scriptTextEl = document.getElementById("scriptText");
const scriptFileEl = document.getElementById("scriptFile");
const styleEl = document.getElementById("style");
const statusEl = document.getElementById("statusMsg");
const resultsEl = document.getElementById("results");
const previewBtn = document.getElementById("previewBtn");
const generateBtn = document.getElementById("generateBtn");

function buildFormData() {
  const fd = new FormData();
  const file = scriptFileEl.files[0];
  if (file) {
    fd.append("file", file);
  } else {
    fd.append("script_text", scriptTextEl.value);
  }
  return fd;
}

function setBusy(busy, message) {
  previewBtn.disabled = busy;
  generateBtn.disabled = busy;
  statusEl.textContent = message || "";
}

previewBtn.addEventListener("click", async () => {
  setBusy(true, "Parsing script into scenes...");
  resultsEl.innerHTML = "";
  try {
    const fd = buildFormData();
    const res = await fetch(`${API_BASE}/api/parse-script`, { method: "POST", body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    const data = await res.json();
    renderScenePreview(data);
    setBusy(false, `Found ${data.scene_count} scene(s).`);
  } catch (err) {
    setBusy(false, `Error: ${err.message}`);
  }
});

generateBtn.addEventListener("click", async () => {
  setBusy(true, "Planning shots, generating prompts, and rendering images — this can take a while...");
  resultsEl.innerHTML = "";
  try {
    const fd = buildFormData();
    fd.append("style", styleEl.value);

    const res = await fetch(`${API_BASE}/api/generate-storyboard`, { method: "POST", body: fd });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    const data = await res.json();
    renderStoryboard(data);
    setBusy(false, `Done: ${data.shot_count} shots across ${data.scene_count} scene(s).`);
  } catch (err) {
    setBusy(false, `Error: ${err.message}`);
  }
});

function renderScenePreview(data) {
  const container = document.createElement("div");
  data.scenes.forEach(scene => {
    const block = document.createElement("div");
    block.className = "scene-block";
    block.innerHTML = `
      <h3>Scene ${scene.scene_number}: ${scene.heading || ""}</h3>
      <p><span class="tag">${scene.location}</span><span class="tag">${scene.time_of_day}</span></p>
      <p>${scene.characters.length ? "Characters: " + scene.characters.join(", ") : "No characters detected"}</p>
      <p style="color:#9a9aa8; font-size:13px; white-space:pre-wrap;">${escapeHtml(scene.text.slice(0, 400))}${scene.text.length > 400 ? "..." : ""}</p>
    `;
    container.appendChild(block);
  });
  resultsEl.appendChild(container);
}

function renderStoryboard(data) {
  const bar = document.createElement("div");
  bar.className = "download-bar";
  bar.innerHTML = `
    <a href="${API_BASE}${data.html_path}" target="_blank"><button>Open Full Storyboard HTML</button></a>
    <a href="${API_BASE}${data.zip_path}"><button class="primary">Download ZIP</button></a>
  `;
  resultsEl.appendChild(bar);

  const grouped = {};
  data.shots.forEach(shot => {
    grouped[shot.scene_number] = grouped[shot.scene_number] || [];
    grouped[shot.scene_number].push(shot);
  });

  Object.keys(grouped).sort((a, b) => a - b).forEach(sceneNum => {
    const block = document.createElement("div");
    block.className = "scene-block";
    const heading = document.createElement("h3");
    heading.textContent = `Scene ${sceneNum}`;
    block.appendChild(heading);

    const grid = document.createElement("div");
    grid.className = "shot-grid";
    grouped[sceneNum].forEach(shot => {
      const card = document.createElement("div");
      card.className = "shot-card";
      const imgHtml = shot.image_url
        ? `<img src="${API_BASE}/outputs/${data.project_id}/${shot.image_url}">`
        : `⚠ ${escapeHtml(shot.image_error || "Image generation failed")}`;
      card.innerHTML = `
        <div class="shot-frame">${imgHtml}</div>
        <div class="shot-meta">
          <span class="tag">Shot ${shot.shot_number}</span>
          <span class="tag">${shot.shot_type}</span>
          <span class="tag">${shot.camera_angle}</span>
          <span class="tag">${shot.duration_seconds}s</span>
          <p>${escapeHtml(shot.description)}</p>
          ${shot.dialogue ? `<p style="font-style:italic;color:#bbb;">"${escapeHtml(shot.dialogue)}"</p>` : ""}
        </div>
      `;
      grid.appendChild(card);
    });
    block.appendChild(grid);
    resultsEl.appendChild(block);
  });
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str || "";
  return div.innerHTML;
}
