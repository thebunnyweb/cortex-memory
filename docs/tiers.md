# Storage Tiers

Cortex Memory is designed to grow with your product — start local with a single pip install, promote to self-hosted Postgres for team deployments, and move to managed cloud for enterprise scale.

---

## Comparison

| | Tier 1: Local | Tier 2: Postgres | Tier 3: Cloud |
|---|---|---|---|
| **Setup** | Zero — one pip install | Postgres + pgvector | API key only |
| **Install** | `pip install 'cortex-memory[local]'` | `pip install 'cortex-memory[postgres]'` | `pip install cortex-memory` |
| **Storage** | ChromaDB (local files) | PostgreSQL + pgvector | Managed |
| **Embeddings** | sentence-transformers (local) | OpenAI text-embedding-3-small | Managed |
| **Scale** | Single machine | Multi-user, team | Unlimited |
| **Persistence** | Local directory | Your Postgres DB | Managed |
| **Best for** | Prototyping, single-user | Production, self-hosted | Enterprise |

---

## Tier 1 — Local

```python
memory = CortexMemory(
    user_id="alice",
    storage="local",
    anthropic_api_key="sk-ant-...",
    persist_directory=".cortex_memory",  # optional, default shown
)
```

Data is written to a local ChromaDB database in `persist_directory`. It survives process restarts and is safe to use across multiple runs.

**Limitations:**
- Single machine only
- No concurrent write safety across multiple processes
- Not suitable for production multi-user deployments

---

## Tier 2 — Postgres

```python
memory = CortexMemory(
    user_id="alice",
    storage="postgres",
    dsn="postgresql://user:pass@localhost:5432/cortex",
    openai_api_key="sk-...",   # used for embeddings
    anthropic_api_key="sk-ant-...",  # used for extraction/synthesis
)
```

### Prerequisites

```sql
-- Run once on your Postgres instance
CREATE EXTENSION IF NOT EXISTS vector;
```

Cortex creates the `cortex_memories` table automatically on first use.

### Schema

```sql
CREATE TABLE cortex_memories (
    id          TEXT        PRIMARY KEY,
    user_id     TEXT        NOT NULL,
    content     TEXT        NOT NULL,
    category    TEXT        NOT NULL,
    confidence  FLOAT       NOT NULL DEFAULT 1.0,
    embedding   vector(1536),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata    JSONB       NOT NULL DEFAULT '{}'
);
```

### Embeddings

Tier 2 uses OpenAI `text-embedding-3-small` (1536 dimensions, ~$0.002 / 1M tokens). Set `OPENAI_API_KEY` in your environment.

---

## Tier 3 — Cloud

```python
memory = CortexMemory(
    user_id="alice",
    storage="cloud",
    cortex_api_key="cx-...",
    cortex_base_url="https://api.cortexmemory.ai",  # optional
)
```

Everything — storage, embeddings, LLM inference — is handled by the Cortex Cloud service. No infrastructure to manage.

**Features:**
- Unlimited scale
- Built-in redundancy and backups
- SOC 2 compliant storage
- Usage dashboard and analytics
- Team management

---

## Switching Tiers

The API is identical across all tiers. To promote from local to Postgres, change one constructor argument:

```python
# Before (Tier 1)
memory = CortexMemory(user_id="alice", storage="local", ...)

# After (Tier 2) — everything else stays the same
memory = CortexMemory(user_id="alice", storage="postgres", dsn="...", ...)
```

---

## Bring Your Own Storage

You can pass any `BaseStorage` subclass directly:

```python
from cortex.storage.base import BaseStorage

class MyRedisStorage(BaseStorage):
    async def add(self, memory): ...
    async def update(self, memory): ...
    async def search(self, user_id, query, limit): ...
    async def get_profile(self, user_id): ...
    async def find_similar(self, user_id, content, threshold): ...
    async def delete(self, user_id): ...

memory = CortexMemory(user_id="alice", storage=MyRedisStorage(), ...)
```
