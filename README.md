# AI Script-to-Storyboard Tool

Turn a video/film script into an AI-generated shot-by-shot storyboard:
scene parsing → character/location detection → shot planning & camera
angles (LLM) → image-generation prompts → storyboard frame images →
a browsable HTML storyboard + downloadable ZIP.

## Image endpoint: what's actually used

`https://idmvton.babydino.co.in` hosts four routes. From its Swagger schema:

| Route | Needs | Usable for storyboard frames? |
|---|---|---|
| `POST /tryon` | `human_img` + `garm_img` (virtual try-on) | ❌ needs a source photo pair, not a text prompt |
| `POST /generate-garment` | `prompt` only (form-urlencoded) | ✅ **used by default** — plain text-to-image |
| `POST /img2img-garment` | `file` + `prompt` (img2img) | ❌ needs a source image |
| `POST /studio-background` | `file` + `prompt` (composite/restyle) | ❌ needs a source image |

Only `/generate-garment` accepts a bare text prompt, so that's what this
app is wired up to by default (`IMAGE_ENDPOINT_PATH=/generate-garment`,
`IMAGE_ENDPOINT_CONTENT_TYPE=form` since it's form-urlencoded, not JSON).
It only exposes a `prompt` field — no negative prompt, seed, step count,
or size controls, so those aren't sent.

The response is a bare JSON string (base64 image data or a URL — the
client in `image_gen.py` handles either). This has been tested against
the confirmed schema with a mocked request/response; you should still
run `python test_image_endpoint.py "some prompt"` once against the live
endpoint to confirm real output quality before generating a full storyboard.

The other three routes (`/tryon`, `/img2img-garment`, `/studio-background`)
aren't wired into the pipeline, but could be useful later — e.g. running a
character's reference portrait through `/img2img-garment` to keep their
look consistent across shots. Everything is config-driven in `.env`
(`IMAGE_ENDPOINT_PATH`, `IMAGE_ENDPOINT_CONTENT_TYPE`,
`IMAGE_ENDPOINT_PAYLOAD_TEMPLATE`, `IMAGE_RESPONSE_KEYS`), so pointing this
at a different route or host entirely is a config change, not a code change.

## Features

- **Script parsing**: upload `.docx` / `.pdf` / `.txt` / `.fountain`, or paste text
- **Scene detection**: screenplay sluglines (`INT./EXT. ... - DAY`), `SCENE N` markers,
  or paragraph-based fallback for plain prose scripts
- **Character detection**: screenplay dialogue cues + spaCy NER fallback
- **Location detection**: from sluglines, with spaCy NER fallback
- **Shot planning**: LLM breaks each scene into shots with shot type, camera
  angle, camera movement, dialogue, and estimated duration
- **Multi-LLM support**: automatic priority fallback across **Groq**,
  **Gemini**, and **Qwen** — no provider picker for the user; whichever
  has a key configured in `.env` is used, with automatic fallback on failure
- **Image generation**: configurable endpoint client (see warning above)
- **Storyboard composer**: outputs a styled HTML storyboard + `shots.json` +
  all frame images, zipped for download
- **Simple frontend**: paste/upload a script, pick provider + style, preview
  scenes, generate the full storyboard, download the ZIP

## Project layout

```
storyboard-ai/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI app & routes
│   │   ├── config.py                   # .env-driven settings
│   │   ├── models/schemas.py           # Pydantic models
│   │   ├── services/
│   │   │   ├── script_parser.py        # orchestrates parsing
│   │   │   ├── scene_detector.py       # scene splitting
│   │   │   ├── character_detector.py   # character detection
│   │   │   ├── location_detector.py    # location detection
│   │   │   ├── llm_providers.py        # Groq / Gemini / Qwen
│   │   │   ├── shot_planner.py         # LLM shot breakdown
│   │   │   ├── prompt_generator.py     # shot -> image prompt
│   │   │   ├── image_gen.py            # configurable image client
│   │   │   └── storyboard_composer.py  # HTML + zip output
│   │   └── utils/file_utils.py         # docx/pdf/txt extraction
│   ├── test_image_endpoint.py          # standalone endpoint probe
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js
```

## Setup

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm   # optional but recommended (NER fallback)

cp .env.example .env
# edit .env: set at least one LLM provider's API key, and check the
# image endpoint section per the warning above

uvicorn app.main:app --reload --port 8000
```

The API is now live at `http://localhost:8000`, with interactive docs at
`http://localhost:8000/docs`.

### 2. Frontend

The frontend is plain static HTML/JS — no build step needed.

```bash
cd frontend
python -m http.server 5500
```

Open `http://localhost:5500` in your browser. It talks to the backend at
`http://localhost:8000` (edit `API_BASE` in `app.js` if you host the
backend elsewhere).

## API reference

### `POST /api/parse-script`
Form data: `script_text` (string) **or** `file` (upload).
Returns detected scenes with characters/location — no LLM/image calls yet.
Good for a quick sanity check before running the expensive full pipeline.

### `POST /api/generate-storyboard`
Form data: `script_text` or `file`, plus optional `style`.
LLM provider is chosen automatically (Groq -> Gemini -> Qwen priority; see below).
Runs the full pipeline and returns all shots (with image URLs or per-shot
errors), a link to the rendered HTML storyboard, and a ZIP download link.

### `GET /api/download/{project_id}`
Downloads the ZIP for a previously generated project
(images + `shots.json` + `storyboard.html`).

## LLM providers: automatic priority fallback

No provider picker for the user. At runtime the app tries, in order:

1. **Groq**
2. **Gemini**
3. **Qwen**

Just fill in whichever key(s) you have in `.env`:
```
GROQ_API_KEY=...
GEMINI_API_KEY=...
QWEN_API_KEY=...
```
Any provider with no key set is skipped automatically. If a configured
provider's call fails (rate limit, outage, bad response), the app falls
through to the next one in the list. Only if all three are unconfigured
or fail does shot planning raise an error (each scene also has a
built-in single-shot fallback so the pipeline still produces *something*
even then).

## Known limitations / next steps

- `/generate-garment` only takes a plain prompt — no negative prompt, seed,
  steps, or resolution control, so shot variety/consistency depends
  entirely on prompt wording. Test output quality with
  `test_image_endpoint.py` before generating a full storyboard.
- Character/location detection is heuristic (regex + spaCy), not perfect —
  works best on properly-formatted screenplay text; plain prose scripts
  fall back to paragraph-chunking and NER, which is rougher.
- No auth/rate-limiting — add if you deploy this beyond local/internal use.
- No persistence/database — projects live on disk under `backend/outputs/`
  until you clean them up.
