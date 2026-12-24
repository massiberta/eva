# src/eva/llm/base.py
from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    @abstractmethod
    async def generate(self, prompt: str, system: str | None = None, **kwargs: Any) -> str:
        """Restituisce la risposta testuale del modello."""
