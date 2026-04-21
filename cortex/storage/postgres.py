from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional
from ..core.models import Memory, MemoryCategory, MemorySearchResult, UserProfile
from ..core.embedding import EmbeddingProvider
from .base import BaseStorage


class PostgresStorage(BaseStorage):
    """
    Tier 2 — Self-hosted Postgres with pgvector.

    Requires: pip install 'cortex-memory[postgres]'
    Schema:   auto-created on first use (vector dimension matches embedding provider)
    """

    def __init__(self, dsn: str, embedding_provider: EmbeddingProvider = None):  # type: ignore[assignment]
        self._dsn  = dsn
        self._pool = None
        if embedding_provider is None:
            from ..core.embedding import OpenAIEmbeddingProvider
            embedding_provider = OpenAIEmbeddingProvider()
        self._embedder = embedding_provider

    async def _pool_(self):
        if self._pool is None:
            try:
                import asyncpg
            except ImportError:
                raise ImportError("Run: pip install 'cortex-memory[postgres]'")
            self._pool = await asyncpg.create_pool(self._dsn)
            await self._migrate()
        return self._pool

    async def _migrate(self) -> None:
        dim = self._embedder.dimensions
        async with self._pool.acquire() as conn:
            await conn.execute(f"""
                CREATE EXTENSION IF NOT EXISTS vector;

                CREATE TABLE IF NOT EXISTS cortex_memories (
                    id          TEXT        PRIMARY KEY,
                    user_id     TEXT        NOT NULL,
                    content     TEXT        NOT NULL,
                    category    TEXT        NOT NULL,
                    confidence  FLOAT       NOT NULL DEFAULT 1.0,
                    embedding   vector({dim}),
                    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    metadata    JSONB       NOT NULL DEFAULT '{{}}'
                );

                CREATE INDEX IF NOT EXISTS idx_cortex_user
                    ON cortex_memories (user_id);

                CREATE INDEX IF NOT EXISTS idx_cortex_embedding
                    ON cortex_memories USING ivfflat (embedding vector_cosine_ops)
                    WITH (lists = 100);
            """)

    async def _embed(self, text: str) -> list[float]:
        [embedding] = await self._embedder.embed([text])
        return embedding

    def _row_to_memory(self, row) -> Memory:
        return Memory(
            id=row["id"],
            user_id=row["user_id"],
            content=row["content"],
            category=MemoryCategory(row["category"]),
            confidence=float(row["confidence"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            metadata=json.loads(row["metadata"]),
        )

    # ── BaseStorage interface ────────────────────────────────────────────────

    async def add(self, memory: Memory) -> None:
        pool      = await self._pool_()
        embedding = await self._embed(memory.content)
        async with pool.acquire() as conn:
            await conn.execute(
                """INSERT INTO cortex_memories
                   (id, user_id, content, category, confidence, embedding,
                    created_at, updated_at, metadata)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)""",
                memory.id, memory.user_id, memory.content, memory.category.value,
                memory.confidence, embedding,
                memory.created_at, memory.updated_at, json.dumps(memory.metadata),
            )

    async def update(self, memory: Memory) -> None:
        pool             = await self._pool_()
        memory.updated_at = datetime.now(timezone.utc)
        embedding        = await self._embed(memory.content)
        async with pool.acquire() as conn:
            await conn.execute(
                """UPDATE cortex_memories
                   SET content=$1, category=$2, confidence=$3,
                       embedding=$4, updated_at=$5, metadata=$6
                   WHERE id=$7""",
                memory.content, memory.category.value, memory.confidence,
                embedding, memory.updated_at, json.dumps(memory.metadata), memory.id,
            )

    async def search(
        self, user_id: str, query: str, limit: int = 5
    ) -> list[MemorySearchResult]:
        pool      = await self._pool_()
        embedding = await self._embed(query)
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT *, 1 - (embedding <=> $1::vector) AS score
                   FROM cortex_memories
                   WHERE user_id = $2
                   ORDER BY score DESC
                   LIMIT $3""",
                embedding, user_id, limit,
            )
        return [
            MemorySearchResult(memory=self._row_to_memory(r), score=float(r["score"]))
            for r in rows
        ]

    async def get_profile(self, user_id: str) -> UserProfile:
        pool = await self._pool_()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT * FROM cortex_memories WHERE user_id=$1 ORDER BY updated_at DESC",
                user_id,
            )
        memories     = [self._row_to_memory(r) for r in rows]
        last_updated = max((m.updated_at for m in memories), default=None)
        return UserProfile(user_id=user_id, memories=memories, last_updated=last_updated)

    async def find_similar(
        self, user_id: str, content: str, threshold: float = 0.9
    ) -> Optional[Memory]:
        results = await self.search(user_id, content, limit=1)
        if results and results[0].score >= threshold:
            return results[0].memory
        return None

    async def delete(self, user_id: str) -> None:
        pool = await self._pool_()
        async with pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM cortex_memories WHERE user_id=$1", user_id
            )
