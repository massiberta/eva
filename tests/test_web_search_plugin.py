from types import TracebackType
from typing import Any, Self

import httpx
import pytest

from eva.plugins.web_search.plugin import register, search_web


@pytest.mark.asyncio
async def test_web_search_unconfigured_fallback() -> None:
    res = await search_web("meteo Cave", max_results=3, searxng_url=None)
    assert res["provider"] == "unconfigured"
    assert res["results"] == []


@pytest.mark.asyncio
async def test_web_search_searxng_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return {
                "results": [
                    {
                        "title": "Risultato 1",
                        "url": "https://example.test/1",
                        "content": "Snippet 1",
                    },
                    {
                        "title": "Risultato 2",
                        "url": "https://example.test/2",
                        "content": "Snippet 2",
                    },
                    {
                        "title": "Risultato 3",
                        "url": "https://example.test/3",
                        "content": "Snippet 3",
                    },
                ]
            }

    class FakeAsyncClient:
        def __init__(self, timeout: float = 10.0) -> None:
            self.timeout = timeout

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(
            self,
            exc_type: type[BaseException] | None,
            exc: BaseException | None,
            tb: TracebackType | None,
        ) -> None:
            return None

        async def get(self, url: str, params: dict[str, Any]) -> FakeResponse:
            captured["url"] = url
            captured["params"] = params
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    res = await search_web(
        "Home Assistant MCP", max_results=2, searxng_url="http://localhost:8080/"
    )
    assert res["provider"] == "searxng"
    assert len(res["results"]) == 2
    assert captured["url"] == "http://localhost:8080/search"
    assert captured["params"]["language"] == "it-IT"

    plugin = register()
    assert plugin.name == "web_search"
    assert len(plugin.tools) == 1
