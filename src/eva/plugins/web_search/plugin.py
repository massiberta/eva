from typing import Any

import httpx

from eva.plugins.loader import EvaPlugin, EvaTool


async def search_web(
    query: str, max_results: int = 5, searxng_url: str | None = None
) -> dict[str, Any]:
    if not searxng_url:
        return {
            "provider": "unconfigured",
            "query": query,
            "results": [],
            "note": "Configura SEARXNG_URL per abilitare la ricerca web in tempo reale.",
        }

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{searxng_url.rstrip('/')}/search",
            params={"q": query, "format": "json", "language": "it-IT"},
        )
        resp.raise_for_status()
        data = resp.json()

    results = [
        {
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "snippet": item.get("content", ""),
        }
        for item in data.get("results", [])[:max_results]
    ]
    return {"provider": "searxng", "query": query, "results": results}


def register() -> EvaPlugin:
    return EvaPlugin(
        name="web_search",
        version="0.1.0",
        tools=[
            EvaTool(
                name="web_search",
                description="Cerca informazioni aggiornate sul web in tempo reale.",
                requires_confirmation=False,
                handler=search_web,
            )
        ],
    )
