"""
Client for the configurable image-generation endpoint.

The babydino IDM-VTON host (https://idmvton.babydino.co.in) exposes several
routes. Confirmed from its live Swagger schema:
  - POST /tryon              multipart/form-data, needs human_img + garm_img
                              (virtual try-on: re-dresses a person photo)
  - POST /generate-garment   application/x-www-form-urlencoded, needs only
                              "prompt" -> plain text-to-image. THIS is what
                              this app is configured to use by default.
  - POST /img2img-garment    multipart/form-data, needs file + prompt (img2img)
  - POST /studio-background  multipart/form-data, needs file + prompt
                              (composites/restyles a background onto file)

Only /generate-garment takes a bare text prompt with no source image, so
it's the one wired up for turning shot descriptions into storyboard frames.
The other three could be used later for e.g. keeping a character's look
consistent across shots (img2img on a reference portrait), but that's not
implemented here. Everything is still config-driven via .env
(IMAGE_ENDPOINT_PATH / IMAGE_ENDPOINT_CONTENT_TYPE /
IMAGE_ENDPOINT_PAYLOAD_TEMPLATE / IMAGE_RESPONSE_KEYS) so swapping to a
different host or route later is a config change, not a code change.
"""
import base64
import re
import httpx

from app.config import settings


class ImageGenError(RuntimeError):
    pass


def _dig(data: dict | list, path: str):
    """Resolve a dotted path like 'images.0' or 'data.image' against a JSON blob."""
    current = data
    for part in path.split("."):
        if isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(current, dict):
            if part not in current:
                return None
            current = current[part]
        else:
            return None
    return current


def _looks_like_base64_image(value: str) -> bool:
    return bool(re.match(r"^(data:image/\w+;base64,)?[A-Za-z0-9+/=]{100,}$", value.strip()))


async def generate_image(prompt: str, negative_prompt: str) -> bytes:
    """
    POST to the configured image endpoint and return raw image bytes.
    Raises ImageGenError with a clear message on any failure so callers
    can surface it per-shot instead of crashing the whole batch.
    """
    url = settings.IMAGE_ENDPOINT_URL.rstrip("/") + settings.IMAGE_ENDPOINT_PATH
    payload = settings.build_image_payload(prompt, negative_prompt)

    async with httpx.AsyncClient(timeout=settings.IMAGE_ENDPOINT_TIMEOUT) as client:
        try:
            if settings.IMAGE_ENDPOINT_CONTENT_TYPE == "form":
                # /generate-garment expects application/x-www-form-urlencoded
                resp = await client.post(url, data=payload)
            else:
                resp = await client.post(url, json=payload)
        except httpx.RequestError as e:
            raise ImageGenError(f"Could not reach image endpoint {url}: {e}") from e

    if resp.status_code != 200:
        raise ImageGenError(f"Image endpoint returned {resp.status_code}: {resp.text[:300]}")

    content_type = resp.headers.get("content-type", "")
    if content_type.startswith("image/"):
        return resp.content

    # Otherwise assume JSON. The confirmed /generate-garment schema returns
    # a bare JSON string (response_model=str) rather than an object.
    try:
        data = resp.json()
    except ValueError as e:
        raise ImageGenError("Image endpoint response was not an image or valid JSON.") from e

    if isinstance(data, str):
        value = data
    else:
        value = None
        for key_path in settings.image_response_key_list:
            value = _dig(data, key_path)
            if value:
                break

    if not value:
        raise ImageGenError(
            f"Could not find image data in response using keys "
            f"{settings.image_response_key_list}. Raw response: {str(data)[:300]}"
        )

    if isinstance(value, str) and value.startswith("http"):
        async with httpx.AsyncClient(timeout=settings.IMAGE_ENDPOINT_TIMEOUT) as client:
            img_resp = await client.get(value)
        if img_resp.status_code != 200:
            raise ImageGenError(f"Could not download generated image from {value}")
        return img_resp.content

    if isinstance(value, str) and _looks_like_base64_image(value):
        b64_data = value.split(",")[-1]
        return base64.b64decode(b64_data)

    raise ImageGenError(f"Unrecognized image value format: {str(value)[:200]}")
