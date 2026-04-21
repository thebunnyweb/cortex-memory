from __future__ import annotations

import httpx
from typing import Optional
from ..core.models import Memory, MemoryCategory, MemorySearchResult, UserProfile
from .base import BaseStorage


class CloudStorage(BaseStorage):
    """
    Tier 3 — Managed Cortex Cloud.
    All storage, embeddings, and LLM inference handled remotely.

    Sign up at https://cortexmemory.ai to get an API key.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.cortexmemory.ai",
    ):
        self._base_url = base_url.rstrip("/")
        self._headers  = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type":  "application/json",
        }

    async def add(self, memory: Memory) -> None:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self._base_url}/v1/memories",
                headers=self._headers,
                json=memory.model_dump(mode="json"),
            )
            r.raise_for_status()

    async def update(self, memory: Memory) -> None:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.put(
                f"{self._base_url}/v1/memories/{memory.id}",
                headers=self._headers,
                json=memory.model_dump(mode="json"),
            )
            r.raise_for_status()

    async def search(
        self, user_id: str, query: str, limit: int = 5
    ) -> list[MemorySearchResult]:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self._base_url}/v1/memories/search",
                headers=self._headers,
                json={"user_id": user_id, "query": query, "limit": limit},
            )
            r.raise_for_status()
        return [
            MemorySearchResult(memory=Memory(**item["memory"]), score=item["score"])
            for item in r.json()["results"]
        ]

    async def get_profile(self, user_id: str) -> UserProfile:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                f"{self._base_url}/v1/users/{user_id}/profile",
                headers=self._headers,
            )
            r.raise_for_status()
        return UserProfile(**r.json())

    async def find_similar(
        self, user_id: str, content: str, threshold: float = 0.9
    ) -> Optional[Memory]:
        results = await self.search(user_id, content, limit=1)
        if results and results[0].score >= threshold:
            return results[0].memory
        return None

    async def delete(self, user_id: str) -> None:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.delete(
                f"{self._base_url}/v1/users/{user_id}/memories",
                headers=self._headers,
            )
            r.raise_for_status()
