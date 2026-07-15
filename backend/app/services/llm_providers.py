"""
Pluggable LLM provider abstraction. Supports Groq, Gemini, and Qwen.
No user-facing selection - generate_with_fallback() tries them in a
fixed priority order (Groq -> Gemini -> Qwen), skipping any provider
with no API key configured and falling through to the next on failure.

All providers expose the same async interface:
    await provider.generate(system_prompt, user_prompt) -> str
"""
import json
import httpx

from app.config import settings


class LLMError(RuntimeError):
    pass


class BaseLLMProvider:
    name = "base"

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        raise NotImplementedError


class GroqProvider(BaseLLMProvider):
    """Groq's OpenAI-compatible chat completions endpoint."""
    name = "groq"
    URL = "https://api.groq.com/openai/v1/chat/completions"

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not settings.GROQ_API_KEY:
            raise LLMError("GROQ_API_KEY is not set in .env")
        headers = {"Authorization": f"Bearer {settings.GROQ_API_KEY}"}
        payload = {
            "model": settings.GROQ_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(self.URL, headers=headers, json=payload)
        if resp.status_code != 200:
            raise LLMError(f"Groq API error {resp.status_code}: {resp.text}")
        data = resp.json()
        return data["choices"][0]["message"]["content"]


class QwenProvider(BaseLLMProvider):
    """Qwen via Alibaba DashScope's OpenAI-compatible mode."""
    name = "qwen"

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not settings.QWEN_API_KEY:
            raise LLMError("QWEN_API_KEY is not set in .env")
        url = f"{settings.QWEN_BASE_URL.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {settings.QWEN_API_KEY}"}
        payload = {
            "model": settings.QWEN_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code != 200:
            raise LLMError(f"Qwen API error {resp.status_code}: {resp.text}")
        data = resp.json()
        return data["choices"][0]["message"]["content"]


class GeminiProvider(BaseLLMProvider):
    """Google Gemini generateContent REST endpoint."""
    name = "gemini"

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not settings.GEMINI_API_KEY:
            raise LLMError("GEMINI_API_KEY is not set in .env")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.4},
        }
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json=payload)
        if resp.status_code != 200:
            raise LLMError(f"Gemini API error {resp.status_code}: {resp.text}")
        data = resp.json()
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as e:
            raise LLMError(f"Unexpected Gemini response shape: {json.dumps(data)[:500]}") from e


_PROVIDERS = {
    "groq": GroqProvider,
    "gemini": GeminiProvider,
    "qwen": QwenProvider,
}

# Fixed runtime priority: try Groq first, then Gemini, then Qwen.
# The user never picks a provider - whichever of these has an API key
# configured (and successfully responds) is used automatically.
_PRIORITY_ORDER = ["groq", "gemini", "qwen"]

_CONFIGURED_KEY_CHECK = {
    "groq": lambda: bool(settings.GROQ_API_KEY),
    "gemini": lambda: bool(settings.GEMINI_API_KEY),
    "qwen": lambda: bool(settings.QWEN_API_KEY),
}


def get_llm_provider(name: str | None = None) -> BaseLLMProvider:
    key = (name or "groq").lower()
    if key not in _PROVIDERS:
        raise LLMError(f"Unknown provider '{key}'. Choose from: {list(_PROVIDERS)}")
    return _PROVIDERS[key]()


async def generate_with_fallback(system_prompt: str, user_prompt: str) -> str:
    """
    Try Groq, then Gemini, then Qwen, in that fixed order. Skips any
    provider whose API key isn't set in .env, and falls through to the
    next provider if a configured one errors out. Raises LLMError only
    if every provider is unconfigured or fails.
    """
    errors: list[str] = []
    for key in _PRIORITY_ORDER:
        if not _CONFIGURED_KEY_CHECK[key]():
            errors.append(f"{key}: no API key configured")
            continue
        provider = _PROVIDERS[key]()
        try:
            return await provider.generate(system_prompt, user_prompt)
        except LLMError as e:
            errors.append(f"{key}: {e}")
            continue

    raise LLMError(
        "All LLM providers failed or are unconfigured. Details: " + "; ".join(errors)
    )
