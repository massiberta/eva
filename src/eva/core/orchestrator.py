from typing import Any

from eva.tools.searxng import SearXNGTool

_WEB_TRIGGERS = (
    "meteo",
    "che tempo",
    "notizie",
    "news",
    "oggi",
    "prezzo",
    "quotazione",
    "orari",
)


class Orchestrator:
    def __init__(
        self,
        llm: Any,
        system_prompt: str = "",
        searxng: SearXNGTool | None = None,
    ) -> None:
        self.llm = llm
        self.system_prompt = system_prompt
        self.searxng = searxng

    async def handle_text(self, text: str) -> str:
        cleaned = text.strip()
        if not cleaned:
            return ""

        cleaned_lower = cleaned.lower()
        context_block = ""
        if self.searxng is not None and any(k in cleaned_lower for k in _WEB_TRIGGERS):
            hits = await self.searxng.search(cleaned, num_results=4)
            context_block = self.searxng.format_for_prompt(hits)

        prompt = f"{context_block}\n\nDomanda utente: {cleaned}" if context_block else cleaned
        response = await self.llm.generate(prompt=prompt, system=self.system_prompt)
        return str(response)

    async def resolve_pending_action(self, action_id: str, approved: bool) -> dict[str, Any]:
        return {
            "action_id": action_id,
            "approved": approved,
            "status": "executed" if approved else "cancelled",
        }