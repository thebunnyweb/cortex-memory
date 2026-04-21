# Security & Privacy

---

## Data Handling

### What is stored

Cortex stores only what your LLM extraction step deems worth remembering — typically: identity facts, preferences, goals, and significant episodes. Raw conversation text is **not** stored. Only the extracted memory strings are persisted.

### Where data lives

| Tier | Data location | Your control |
|---|---|---|
| Local | Your machine (`.cortex_memory/`) | Full |
| Postgres | Your Postgres instance | Full |
| Cloud | Cortex Cloud (SOC 2) | Shared |

For Tier 1 and Tier 2, your data never leaves your infrastructure.

---

## API Security

The built-in REST server (`cortex-server`) has **no authentication by default**. For any deployment beyond localhost, you must add an auth layer.

### Recommended: API Gateway or reverse proxy

```nginx
# nginx — require Authorization header
location /v1/ {
    auth_request /auth;
    proxy_pass http://cortex:8765;
}
```

### Or: Add a middleware to the FastAPI app

```python
from fastapi import Request, HTTPException
from cortex.server.app import app

@app.middleware("http")
async def require_api_key(request: Request, call_next):
    key = request.headers.get("X-API-Key")
    if key != os.getenv("MY_SECRET_KEY"):
        raise HTTPException(status_code=401)
    return await call_next(request)
```

---

## User Data Isolation

Every memory is scoped to a `user_id`. The storage layer enforces this at the query level — a search for `user_id="alice"` will never return memories for `user_id="bob"`.

For multi-tenant deployments, ensure `user_id` values are non-guessable (UUIDs, not incrementing integers).

---

## Deleting User Data (GDPR / CCPA)

To delete all data for a user:

```python
await memory.clear()      # SDK
```

```bash
curl -X DELETE http://localhost:8765/v1/memory/{user_id}
```

This permanently removes all memories from the storage backend. For Tier 2 (Postgres), the rows are hard-deleted (no soft deletes).

---

## LLM Data Transmission

Memory extraction and synthesis require sending conversation text to an LLM API (Anthropic or OpenAI). Ensure your agreements with those providers cover your use case, particularly around data retention and training opt-outs.

Anthropic: data sent via the API is not used for training by default.
OpenAI: check your org's data processing agreement.

For fully air-gapped deployments, implement a custom `LLMProvider` using a local model (Ollama, vLLM, etc.).

---

## Custom LLM (Air-gapped)

```python
from cortex.core.llm import LLMProvider
from typing import Any

class OllamaProvider:
    async def extract(self, conversation: list[dict]) -> dict[str, Any]:
        # call your local Ollama endpoint
        ...

    async def synthesize(self, query: str, memories_text: str) -> str:
        # call your local Ollama endpoint
        ...

memory = CortexMemory(
    user_id="alice",
    storage="local",
    llm=OllamaProvider(),  # pass the instance directly
)
```
