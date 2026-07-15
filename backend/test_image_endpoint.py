"""
Standalone helper to probe your image-generation endpoint before wiring it
into the full pipeline. Run this after checking the Swagger UI (/docs) of
your endpoint to confirm the request/response shape, and adjust
IMAGE_ENDPOINT_PATH / IMAGE_ENDPOINT_PAYLOAD_TEMPLATE / IMAGE_RESPONSE_KEYS
in .env accordingly.

Usage:
    python test_image_endpoint.py "a wide shot of a coffee shop at dawn"
"""
import asyncio
import sys
from pathlib import Path

from app.services.image_gen import generate_image
from app.services.prompt_generator import DEFAULT_NEGATIVE_PROMPT


async def main():
    prompt = sys.argv[1] if len(sys.argv) > 1 else "a wide establishing shot of a rainy city street at night"
    print(f"Sending prompt: {prompt!r}")
    try:
        image_bytes = await generate_image(prompt, DEFAULT_NEGATIVE_PROMPT)
    except Exception as e:
        print(f"FAILED: {e}")
        return
    out_path = Path("test_output.png")
    out_path.write_bytes(image_bytes)
    print(f"Success! Wrote {len(image_bytes)} bytes to {out_path.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())
