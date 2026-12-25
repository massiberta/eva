from dataclasses import dataclass
from typing import Any

import httpx
import structlog

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class SearchHit:
    title: str
    url: str
    snippet: str
    engine: str = ""


class SearXNGTool:
    def __init__(self, base_url: str, timeout_s: float = 8.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    async def search(
        self,
        query: str,
        *,
        num_results: int = 5,
        language: str = "it-IT",
    ) -> list[SearchHit]:
        if not self.base_url:
            return []

        params: dict[str, Any] = {
            "q": query,
            "format": "json",
            "language": language,
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                resp = await client.get(f"{self.base_url}/search", params=params)
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError, OSError) as exc:
            logger.warning("searxng_search_failed", query=query, error=str(exc))
            return []

        hits: list[SearchHit] = []
        for item in data.get("results", [])[:num_results]:
            hits.append(
                SearchHit(
                    title=str(item.get("title") or "").strip(),
                    url=str(item.get("url") or "").strip(),
                    snippet=str(item.get("content") or "").strip(),
                    engine=str(item.get("engine") or "").strip(),
                )
            )
        return hits

    @staticmethod
    def format_for_prompt(hits: list[SearchHit]) -> str:
        if not hits:
            return ""
        lines = ["Risultati web (SearXNG):"]
        for i, h in enumerate(hits, start=1):
            lines.append(f"{i}. {h.title} — {h.url}\n   {h.snippet}")
        return "\n".join(lines)