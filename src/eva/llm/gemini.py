# src/eva/llm/gemini.py
from typing import Any

from google import genai
from google.genai import types

from eva.llm.base import LLMProvider


class GeminiProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def generate(self, prompt: str, system: str | None = None, **kwargs: Any) -> str:
        config = types.GenerateContentConfig(system_instruction=system) if system else None
        resp = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=config,
        )
        return resp.text or ""
