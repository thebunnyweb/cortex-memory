from __future__ import annotations

from .models import MemorySearchResult
from .llm import LLMProvider
from ..storage.base import BaseStorage


class MemoryRetriever:
    def __init__(self, llm: LLMProvider, storage: BaseStorage):
        self._llm     = llm
        self._storage = storage

    async def search(
        self, user_id: str, query: str, limit: int = 5
    ) -> list[MemorySearchResult]:
        return await self._storage.search(user_id, query, limit=limit)

    async def get_context(self, user_id: str, query: str, limit: int = 8) -> str:
        results = await self._storage.search(user_id, query, limit=limit)
        if not results:
            return ""

        relevant = [r for r in results if r.score > 0.3] or results[:3]

        memories_text = "\n".join(
            f"[{r.memory.category.value}] {r.memory.content}"
            for r in relevant
        )

        # For 1-2 memories, return directly — no need to synthesize
        if len(relevant) <= 2:
            return memories_text

        return await self._llm.synthesize(query, memories_text)
