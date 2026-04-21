# API Reference

---

## CortexMemory

```python
from cortex import CortexMemory
```

### Constructor

```python
CortexMemory(
    user_id:  str,
    storage:  "local" | "postgres" | "cloud" | BaseStorage = "local",
    llm:      "anthropic" | "openai" | LLMProvider = "anthropic",

    # Tier 1 (local)
    persist_directory: str = ".cortex_memory",

    # Tier 2 (postgres)
    dsn: str = "",

    # Tier 3 (cloud)
    cortex_api_key:  str = "",
    cortex_base_url: str = "https://api.cortexmemory.ai",

    # LLM keys
    anthropic_api_key: str | None = None,
    openai_api_key:    str | None = None,
    model:             str = "claude-opus-4-7",  # or "gpt-4o"
)
```

---

### `add`

```python
await memory.add(messages: list[dict[str, str]]) -> ExtractionResult
```

Extract memories from a conversation and store them.

**`messages`** format:
```python
[
    {"role": "user",      "content": "I'm Alice, a Python engineer."},
    {"role": "assistant", "content": "Nice to meet you!"},
]
```

**Returns:** `ExtractionResult`

```python
class ExtractionResult(BaseModel):
    memories: list[dict]  # raw extracted memories
    summary:  str         # one-sentence conversation summary
```

---

### `get_context`

```python
await memory.get_context(query: str) -> str
```

Return a synthesized context paragraph ready to inject into a system prompt.

For 1–2 relevant memories, returns them directly formatted.
For 3+ memories, uses the LLM to synthesize a coherent paragraph.

Returns an empty string if no memories exist for this user.

---

### `search`

```python
await memory.search(query: str, limit: int = 5) -> list[MemorySearchResult]
```

Semantic search over stored memories.

**Returns:** list of `MemorySearchResult`

```python
class MemorySearchResult(BaseModel):
    memory: Memory
    score:  float   # 0.0 (irrelevant) to 1.0 (identical)
```

---

### `get_profile`

```python
await memory.get_profile() -> UserProfile
```

Return the full memory profile.

```python
class UserProfile(BaseModel):
    user_id:      str
    memories:     list[Memory]
    last_updated: datetime | None

    def by_category(self, category: MemoryCategory) -> list[Memory]: ...
    @property
    def summary(self) -> str: ...  # formatted text block
```

---

### `clear`

```python
await memory.clear() -> None
```

Delete all memories for this user. Irreversible.

---

### Sync wrappers

For synchronous codebases (Rasa, Flask, etc.):

```python
memory.add_sync(messages)          # → ExtractionResult
memory.get_context_sync(query)     # → str
memory.search_sync(query, limit)   # → list[MemorySearchResult]
memory.get_profile_sync()          # → UserProfile
```

---

## Memory

```python
from cortex import Memory, MemoryCategory
```

```python
class Memory(BaseModel):
    id:          str             # UUID
    user_id:     str
    content:     str             # the memory text
    category:    MemoryCategory  # see below
    confidence:  float           # 0.0–1.0
    created_at:  datetime
    updated_at:  datetime
    metadata:    dict
```

### MemoryCategory

```python
class MemoryCategory(str, Enum):
    IDENTITY   = "identity"
    PREFERENCE = "preference"
    GOAL       = "goal"
    EPISODE    = "episode"
    FACT       = "fact"
```

---

## REST API

When running `cortex-server`:

### `GET /health`

```json
{"status": "ok", "version": "0.1.0"}
```

### `POST /v1/memory/ingest`

```json
{
  "user_id":  "alice",
  "messages": [
    {"role": "user",      "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
```

Response:
```json
{
  "ok":                 true,
  "memories_extracted": 3,
  "summary":            "Alice is a Python engineer building a fraud detection service."
}
```

### `POST /v1/memory/search`

```json
{"user_id": "alice", "query": "technical preferences", "limit": 5}
```

Response:
```json
{
  "results": [
    {
      "memory": {"id": "...", "content": "Prefers async/await", "category": "preference", ...},
      "score": 0.87
    }
  ]
}
```

### `POST /v1/memory/context`

```json
{"user_id": "alice", "query": "How do I optimize my Redis client?"}
```

Response:
```json
{"context": "Alice is a Python backend engineer..."}
```

### `GET /v1/memory/{user_id}/profile`

Returns the full `UserProfile` object as JSON.

### `DELETE /v1/memory/{user_id}`

Deletes all memories for the user.

---

## MCP Tools

When running `cortex-mcp`:

### `cortex_remember`

```
user_id:  str        — unique user identifier
messages: list[dict] — [{role, content}]
```

Returns: `"Saved N memories. Summary: ..."`

### `cortex_recall`

```
user_id: str — unique user identifier
query:   str — current message or topic
```

Returns: synthesized context string

### `cortex_profile`

```
user_id: str — unique user identifier
```

Returns: formatted profile summary

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Anthropic API key |
| `OPENAI_API_KEY` | — | OpenAI API key (Tier 2 embeddings) |
| `CORTEX_STORAGE` | `local` | Storage tier: `local`, `postgres`, `cloud` |
| `CORTEX_PERSIST_DIR` | `.cortex_memory` | Tier 1 storage directory |
| `CORTEX_POSTGRES_DSN` | — | Tier 2 Postgres connection string |
| `CORTEX_API_KEY` | — | Tier 3 cloud API key |
| `CORTEX_BASE_URL` | `https://api.cortexmemory.ai` | Tier 3 base URL |
| `CORTEX_HOST` | `0.0.0.0` | Server bind host |
| `CORTEX_PORT` | `8765` | Server bind port |
