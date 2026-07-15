"""
Central configuration. Reads from .env (see .env.example for all options).
"""
import json
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"

    QWEN_API_KEY: str = ""
    QWEN_MODEL: str = "qwen-plus"
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    # Image generation endpoint.
    # The confirmed working text->image route on the babydino IDM-VTON host
    # is POST /generate-garment, sent as application/x-www-form-urlencoded
    # with a single required "prompt" field. Its sibling routes /tryon
    # (needs human_img + garm_img), /img2img-garment, and /studio-background
    # (both need file + prompt) are img2img/compositing routes, not usable
    # for generating a scene from a text prompt alone.
    IMAGE_ENDPOINT_URL: str = "https://idmvton.babydino.co.in"
    IMAGE_ENDPOINT_PATH: str = "/generate-garment"
    # "form" = application/x-www-form-urlencoded (what /generate-garment expects)
    # "json" = application/json (for other SDXL-style hosts you might swap in later)
    IMAGE_ENDPOINT_CONTENT_TYPE: str = "form"
    IMAGE_ENDPOINT_PAYLOAD_TEMPLATE: str = '{"prompt": "{prompt}"}'
    # Response is a bare JSON string (per the confirmed schema: response_model=str).
    # These dotted-path keys are only consulted if the response turns out to be
    # a JSON object instead of a bare string (e.g. if you point this at a
    # different endpoint later).
    IMAGE_RESPONSE_KEYS: str = "image,output,images.0,url,data.image"
    IMAGE_ENDPOINT_TIMEOUT: int = 120

    OUTPUT_DIR: str = "./outputs"
    MAX_UPLOAD_MB: int = 15

    @property
    def image_response_key_list(self) -> list[str]:
        return [k.strip() for k in self.IMAGE_RESPONSE_KEYS.split(",") if k.strip()]

    def build_image_payload(self, prompt: str, negative_prompt: str) -> dict:
        """
        Fill the configurable payload template with the given prompt text.
        Uses plain substring replacement (not str.format) because the
        template is itself a JSON object full of literal '{' '}' braces,
        which str.format would misinterpret as its own field markers.
        """
        safe_prompt = prompt.replace('"', "'")
        safe_negative = negative_prompt.replace('"', "'")
        filled = self.IMAGE_ENDPOINT_PAYLOAD_TEMPLATE
        filled = filled.replace("{prompt}", safe_prompt)
        filled = filled.replace("{negative_prompt}", safe_negative)
        return json.loads(filled)


settings = Settings()
