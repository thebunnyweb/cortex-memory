from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional
from ..core.models import Memory, MemoryCategory, MemorySearchResult, UserProfile
from ..core.embedding import EmbeddingProvider
from .base import BaseStorage


class LocalStorage(BaseStorage):
    """
    Tier 1 — ChromaDB-backed local storage.

    Embeddings are computed by the injected EmbeddingProvider and passed to
    ChromaDB as pre-computed vectors — ChromaDB's hidden default EF is never used.

    Default provider: LocalEmbeddingProvider (all-MiniLM-L6-v2, onnxruntime,
    ~23 MB downloaded once to ~/.cache/chroma/, no API key required).
    """

    def __init__(
        self,
        persist_directory:  str               = ".cortex_memory",
        embedding_provider: EmbeddingProvider = None,  # type: ignore[assignment]
    ) -> None:
        try:
            import chromadb
        except ImportError:
            raise ImportError("Run: pip install 'cortex-memory[local]'")

        if embedding_provider is None:
            from ..core.embedding import LocalEmbeddingProvider
            embedding_provider = LocalEmbeddingProvider()

        self._embedder   = embedding_provider
        self._chroma     = chromadb.PersistentClient(path=persist_directory)
        # No embedding_function passed — we supply pre-computed vectors ourselves
        self._collection = self._chroma.get_or_create_collection(
            name="cortex_memories",
            metadata={"hnsw:space": "cosine"},
        )

    # ── helpers ──────────────────────────────────────────────────────────────

    def _to_meta(self, memory: Memory) -> dict:
        return {
            "user_id":    memory.user_id,
            "category":   memory.category.value,
            "confidence": memory.confidence,
            "created_at": memory.created_at.isoformat(),
            "updated_at": memory.updated_at.isoformat(),
            "extra":      json.dumps(memory.metadata),
        }

    def _from_meta(self, doc_id: str, document: str, meta: dict) -> Memory:
        return Memory(
            id=doc_id,
            user_id=meta["user_id"],
            content=document,
            category=MemoryCategory(meta["category"]),
            confidence=float(meta.get("confidence", 1.0)),
            created_at=datetime.fromisoformat(meta["created_at"]),
            updated_at=datetime.fromisoformat(meta["updated_at"]),
            metadata=json.loads(meta.get("extra", "{}")),
        )

    # ── BaseStorage interface ────────────────────────────────────────────────

    async def add(self, memory: Memory) -> None:
        [embedding] = await self._embedder.embed([memory.content])
        self._collection.add(
            ids=[memory.id],
            documents=[memory.content],
            embeddings=[embedding],
            metadatas=[self._to_meta(memory)],
        )

    async def update(self, memory: Memory) -> None:
        memory.updated_at = datetime.now(timezone.utc)
        [embedding] = await self._embedder.embed([memory.content])
        self._collection.update(
            ids=[memory.id],
            documents=[memory.content],
            embeddings=[embedding],
            metadatas=[self._to_meta(memory)],
        )

    async def search(
        self, user_id: str, query: str, limit: int = 5
    ) -> list[MemorySearchResult]:
        total = self._collection.count()
        if total == 0:
            return []

        [query_embedding] = await self._embedder.embed([query])
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=min(limit, total),
            where={"user_id": user_id},
        )

        if not results["ids"][0]:
            return []

        items = []
        for i, doc_id in enumerate(results["ids"][0]):
            memory = self._from_meta(
                doc_id,
                results["documents"][0][i],
                results["metadatas"][0][i],
            )
            score = max(0.0, 1.0 - results["distances"][0][i])
            items.append(MemorySearchResult(memory=memory, score=score))

        return sorted(items, key=lambda x: x.score, reverse=True)

    async def get_profile(self, user_id: str) -> UserProfile:
        if self._collection.count() == 0:
            return UserProfile(user_id=user_id)

        results = self._collection.get(where={"user_id": user_id})
        if not results["ids"]:
            return UserProfile(user_id=user_id)

        memories = [
            self._from_meta(doc_id, doc, meta)
            for doc_id, doc, meta in zip(
                results["ids"], results["documents"], results["metadatas"]
            )
        ]
        last_updated = max((m.updated_at for m in memories), default=None)
        return UserProfile(user_id=user_id, memories=memories, last_updated=last_updated)

    async def find_similar(
        self, user_id: str, content: str, threshold: float = 0.9
    ) -> Optional[Memory]:
        if self._collection.count() == 0:
            return None

        [embedding] = await self._embedder.embed([content])
        results = self._collection.query(
            query_embeddings=[embedding],
            n_results=1,
            where={"user_id": user_id},
        )
        if not results["ids"][0]:
            return None

        score = max(0.0, 1.0 - results["distances"][0][0])
        if score >= threshold:
            return self._from_meta(
                results["ids"][0][0],
                results["documents"][0][0],
                results["metadatas"][0][0],
            )
        return None

    async def delete(self, user_id: str) -> None:
        results = self._collection.get(where={"user_id": user_id})
        if results["ids"]:
            self._collection.delete(ids=results["ids"])
