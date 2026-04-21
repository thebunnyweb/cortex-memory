from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional
from ..core.models import Memory, MemorySearchResult, UserProfile


class BaseStorage(ABC):
    @abstractmethod
    async def add(self, memory: Memory) -> None: ...

    @abstractmethod
    async def update(self, memory: Memory) -> None: ...

    @abstractmethod
    async def search(
        self, user_id: str, query: str, limit: int = 5
    ) -> list[MemorySearchResult]: ...

    @abstractmethod
    async def get_profile(self, user_id: str) -> UserProfile: ...

    @abstractmethod
    async def find_similar(
        self, user_id: str, content: str, threshold: float = 0.9
    ) -> Optional[Memory]: ...

    @abstractmethod
    async def delete(self, user_id: str) -> None: ...
