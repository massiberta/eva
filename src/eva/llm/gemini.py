import asyncio

import structlog
from google import genai
from google.genai import errors, types

logger = structlog.get_logger(__name__)

_RETRYABLE_STATUS_CODES = {429, 500, 503, 504}


class GeminiProvider:
    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        max_retries: int = 3,
        base_delay_s: float = 1.0,
    ) -> None:
        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.max_retries = max_retries
        self.base_delay_s = base_delay_s

    async def generate(self, prompt: str, system: str = "") -> str:
        config = types.GenerateContentConfig(
            system_instruction=system or None,
        )

        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = await self.client.aio.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )
                return str(response.text or "").strip()
            except errors.APIError as exc:
                last_exc = exc
                status_code = getattr(exc, "code", None)
                if status_code in _RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    delay = self.base_delay_s * (2 ** (attempt - 1))
                    logger.warning(
                        "gemini_retryable_error",
                        model=self.model,
                        status_code=status_code,
                        attempt=attempt,
                        delay_s=delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise

        if last_exc is not None:
            raise last_exc
        return ""