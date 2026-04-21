from __future__ import annotations

import os
from typing import Any

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
except ImportError:
    raise ImportError("Run: pip install 'cortex-memory[server]'")

from pydantic import BaseModel
from ..client import CortexMemory

# ── Per-user client cache ─────────────────────────────────────────────────────

_clients: dict[str, CortexMemory] = {}


def _get_client(user_id: str) -> CortexMemory:
    if user_id not in _clients:
        _clients[user_id] = CortexMemory(
            user_id=user_id,
            storage=os.getenv("CORTEX_STORAGE", "local"),                    # type: ignore[arg-type]
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            persist_directory=os.getenv("CORTEX_PERSIST_DIR", ".cortex_memory"),
            dsn=os.getenv("CORTEX_POSTGRES_DSN", ""),
            cortex_api_key=os.getenv("CORTEX_API_KEY", ""),
        )
    return _clients[user_id]


# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Cortex Memory",
    description="Universal pluggable memory layer for AI applications",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / response schemas ────────────────────────────────────────────────

class IngestRequest(BaseModel):
    user_id:  str
    messages: list[dict[str, str]]


class SearchRequest(BaseModel):
    user_id: str
    query:   str
    limit:   int = 5


class ContextRequest(BaseModel):
    user_id: str
    query:   str


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.post("/v1/memory/ingest")
async def ingest(req: IngestRequest):
    """Extract and store memories from a conversation."""
    client = _get_client(req.user_id)
    result = await client.add(req.messages)
    return {
        "ok":                True,
        "memories_extracted": len(result.memories),
        "summary":            result.summary,
    }


@app.post("/v1/memory/search")
async def search(req: SearchRequest):
    """Search memories by semantic similarity."""
    client  = _get_client(req.user_id)
    results = await client.search(req.query, limit=req.limit)
    return {
        "results": [
            {"memory": r.memory.model_dump(mode="json"), "score": r.score}
            for r in results
        ]
    }


@app.post("/v1/memory/context")
async def context(req: ContextRequest):
    """Return synthesized context ready to inject into a system prompt."""
    client  = _get_client(req.user_id)
    ctx     = await client.get_context(req.query)
    return {"context": ctx}


@app.get("/v1/memory/{user_id}/profile")
async def profile(user_id: str):
    """Return the full memory profile for a user."""
    client = _get_client(user_id)
    p      = await client.get_profile()
    return p.model_dump(mode="json")


@app.delete("/v1/memory/{user_id}")
async def clear(user_id: str):
    """Delete all memories for a user."""
    client = _get_client(user_id)
    await client.clear()
    return {"ok": True}


# ── Entry point ───────────────────────────────────────────────────────────────

def run():
    uvicorn.run(
        "cortex.server.app:app",
        host=os.getenv("CORTEX_HOST", "0.0.0.0"),
        port=int(os.getenv("CORTEX_PORT", "8765")),
        reload=os.getenv("CORTEX_RELOAD", "false").lower() == "true",
    )


if __name__ == "__main__":
    run()
