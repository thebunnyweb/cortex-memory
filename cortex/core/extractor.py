from __future__ import annotations

from typing import Any
from .models import Memory, MemoryCategory, ExtractionResult
from .llm import LLMProvider
from ..storage.base import BaseStorage


class MemoryExtractor:
    def __init__(self, llm: LLMProvider, storage: BaseStorage):
        self._llm     = llm
        self._storage = storage

    async def extract_and_store(
        self,
        user_id: str,
        conversation: list[dict[str, str]],
    ) -> ExtractionResult:
        raw    = await self._llm.extract(conversation)
        result = ExtractionResult(
            memories=raw.get("memories", []),
            summary=raw.get("summary", ""),
        )

        for raw_mem in result.memories:
            content = (raw_mem.get("content") or "").strip()
            if not content:
                continue

            try:
                category = MemoryCategory(raw_mem.get("category", "fact"))
            except ValueError:
                category = MemoryCategory.FACT

            confidence = float(raw_mem.get("confidence", 1.0))

            existing = await self._storage.find_similar(user_id, content, threshold=0.88)
            if existing:
                existing.content    = content
                existing.confidence = min(1.0, (existing.confidence + confidence) / 2 + 0.05)
                await self._storage.update(existing)
            else:
                await self._storage.add(
                    Memory(
                        user_id=user_id,
                        content=content,
                        category=category,
                        confidence=confidence,
                    )
                )

        return result
