from __future__ import annotations

import asyncio
import functools
import inspect
from typing import Callable, Literal, Optional, Union

from .core.models import Memory, MemorySearchResult, UserProfile, ExtractionResult
from .core.extractor import MemoryExtractor
from .core.retriever import MemoryRetriever
from .core.llm import LLMProvider, AnthropicProvider
from .core.embedding import EmbeddingProvider
from .storage.base import BaseStorage

StorageTier      = Literal["local", "postgres", "cloud"]
LLMBackend       = Literal["anthropic", "openai"]
EmbeddingBackend = Literal["local", "openai", "cohere", "bedrock"]


def _build_embedding(
    backend: Union[EmbeddingBackend, EmbeddingProvider, None],
    **kw,
) -> Optional[EmbeddingProvider]:
    """None means each storage tier picks its own sensible default."""
    if backend is None:
        return None
    if isinstance(backend, EmbeddingProvider):
        return backend
    if backend == "local":
        from .core.embedding import LocalEmbeddingProvider
        return LocalEmbeddingProvider()
    if backend == "openai":
        from .core.embedding import OpenAIEmbeddingProvider
        return OpenAIEmbeddingProvider(
            api_key=kw.get("openai_api_key"),
            model=kw.get("embedding_model", "text-embedding-3-small"),
            base_url=kw.get("embedding_base_url"),
            extra_headers=kw.get("embedding_headers"),
            client=kw.get("embedding_client"),
        )
    if backend == "cohere":
        from .core.embedding import CohereEmbeddingProvider
        return CohereEmbeddingProvider(
            api_key=kw.get("cohere_api_key"),
            model=kw.get("embedding_model", "embed-english-v3.0"),
            client=kw.get("embedding_client"),
        )
    if backend == "bedrock":
        from .core.embedding import BedrockEmbeddingProvider
        return BedrockEmbeddingProvider(
            model=kw.get("embedding_model", "amazon.titan-embed-text-v1"),
            aws_region=kw.get("aws_region"),
            client=kw.get("embedding_client"),
        )
    raise ValueError(f"Unknown embedding backend: {backend!r}")


def _build_storage(
    tier: Union[StorageTier, BaseStorage],
    embedding: Optional[EmbeddingProvider],
    **kw,
) -> BaseStorage:
    if isinstance(tier, BaseStorage):
        return tier
    if tier == "local":
        from .storage.local import LocalStorage
        return LocalStorage(
            persist_directory=kw.get("persist_directory", ".cortex_memory"),
            embedding_provider=embedding,   # None → LocalEmbeddingProvider default
        )
    if tier == "postgres":
        from .storage.postgres import PostgresStorage
        return PostgresStorage(
            dsn=kw["dsn"],
            embedding_provider=embedding,   # None → OpenAIEmbeddingProvider default
        )
    if tier == "cloud":
        from .storage.cloud import CloudStorage
        return CloudStorage(
            api_key=kw["cortex_api_key"],
            base_url=kw.get("cortex_base_url", "https://api.cortexmemory.ai"),
        )
    raise ValueError(f"Unknown storage tier: {tier!r}")


def _build_llm(backend: Union[LLMBackend, LLMProvider], **kw) -> LLMProvider:
    if isinstance(backend, LLMProvider):
        return backend
    if backend == "anthropic":
        return AnthropicProvider(
            api_key=kw.get("anthropic_api_key"),
            model=kw.get("model", "claude-opus-4-7"),
        )
    if backend == "openai":
        from .core.llm import OpenAIProvider
        return OpenAIProvider(
            api_key=kw.get("openai_api_key"),
            model=kw.get("model", "gpt-4o"),
        )
    raise ValueError(f"Unknown LLM backend: {backend!r}")


def _inject_context(messages: list[dict], context: str) -> list[dict]:
    """Inject memory context into messages in a provider-agnostic way.

    - If a system message already exists (OpenAI style), append to it.
    - Otherwise prepend context to the first user message — works with
      Anthropic, OpenAI, and any other provider.
    """
    messages = list(messages)
    context_block = f"[Relevant context about this user: {context}]"
    if messages and messages[0].get("role") == "system":
        messages[0] = {
            **messages[0],
            "content": f"{messages[0]['content']}\n\n{context_block}",
        }
    else:
        for i, msg in enumerate(messages):
            if msg.get("role") == "user":
                messages[i] = {**msg, "content": f"{context_block}\n\n{msg['content']}"}
                break
    return messages


def _for_user(memory: "CortexMemory", user_id: str) -> "CortexMemory":
    """Return a CortexMemory scoped to a different user_id, reusing shared infra."""
    if user_id == memory.user_id:
        return memory
    clone = object.__new__(CortexMemory)
    clone.user_id    = user_id
    clone._storage   = memory._storage
    clone._llm       = memory._llm
    clone._extractor = MemoryExtractor(clone._llm, clone._storage)
    clone._retriever = MemoryRetriever(clone._llm, clone._storage)
    return clone


class CortexMemory:
    """
    Universal pluggable memory layer for AI applications.

    Quick start:
        memory = CortexMemory(user_id="alice", storage="local",
                              anthropic_api_key="sk-ant-...")

        @memory.wrap
        async def chat(messages, user_id):
            return await llm(messages)

    Tiers:
        local    — ChromaDB, persists to disk, zero setup
        postgres — pgvector, self-hosted, team scale
        cloud    — Managed Cortex Cloud, enterprise grade
    """

    def __init__(
        self,
        user_id:   str,
        storage:   Union[StorageTier, BaseStorage]                         = "local",
        llm:       Union[LLMBackend, LLMProvider]                          = "anthropic",
        embedding: Union[EmbeddingBackend, EmbeddingProvider, None]        = None,
        **kwargs,
    ):
        self.user_id    = user_id
        emb             = _build_embedding(embedding, **kwargs)
        self._storage   = _build_storage(storage, emb, **kwargs)
        self._llm       = _build_llm(llm, **kwargs)
        self._extractor = MemoryExtractor(self._llm, self._storage)
        self._retriever = MemoryRetriever(self._llm, self._storage)

    # ── Core async API ───────────────────────────────────────────────────────

    async def add(self, messages: list) -> ExtractionResult:
        """Extract memories from a conversation and store them."""
        return await self._extractor.extract_and_store(self.user_id, messages)

    async def search(self, query: str, limit: int = 5) -> list:
        """Search memories by semantic similarity to a query."""
        return await self._retriever.search(self.user_id, query, limit=limit)

    async def get_context(self, query: str) -> str:
        """Return a synthesized context string ready to inject into a system prompt."""
        return await self._retriever.get_context(self.user_id, query)

    async def get_profile(self) -> UserProfile:
        """Return the full memory profile for this user."""
        return await self._storage.get_profile(self.user_id)

    async def clear(self) -> None:
        """Delete all memories for this user."""
        await self._storage.delete(self.user_id)

    # ── Decorators ───────────────────────────────────────────────────────────

    def wrap(
        self,
        func: Optional[Callable] = None,
        *,
        messages_param: str = "messages",
        user_id_param:  str = "user_id",
    ):
        """
        Decorator: automatically loads memory before and saves after any LLM call.

        The decorated function must:
          - Accept a `messages` param (list of {role, content} dicts)
          - Return the assistant reply as a string

        Optionally accept a `user_id` param for multi-user apps.

        Usage:
            @memory.wrap
            async def chat(messages: list, user_id: str) -> str:
                return await llm(messages)

            # Sync works too
            @memory.wrap
            def chat(messages: list, user_id: str) -> str:
                return llm_sync(messages)
        """
        def decorator(fn: Callable) -> Callable:
            sig    = inspect.signature(fn)
            params = set(sig.parameters)

            @functools.wraps(fn)
            async def _async(*args, **kwargs):
                bound = sig.bind(*args, **kwargs)
                bound.apply_defaults()

                messages = bound.arguments.get(messages_param)
                user_id  = bound.arguments.get(user_id_param, self.user_id)
                mem      = _for_user(self, user_id)

                # Inject memory context into messages before the LLM call
                if messages:
                    query   = messages[-1].get("content", "") if messages else ""
                    context = await mem.get_context(query)
                    if context:
                        bound.arguments[messages_param] = _inject_context(messages, context)

                result = await fn(*bound.args, **bound.kwargs)

                # Save original messages + assistant reply (without injected context)
                if messages:
                    await mem.add(messages + [{"role": "assistant", "content": str(result)}])

                return result

            @functools.wraps(fn)
            def _sync(*args, **kwargs):
                return asyncio.run(_async(*args, **kwargs))

            return _async if inspect.iscoroutinefunction(fn) else _sync

        # Support both @memory.wrap and @memory.wrap()
        return decorator(func) if func is not None else decorator

    def node(
        self,
        func: Optional[Callable] = None,
        *,
        messages_key: str = "messages",
        user_id_key:  str = "user_id",
    ):
        """
        Decorator for LangGraph nodes: one decorator replaces three nodes.

        Automatically injects memory context before the node runs and saves
        the exchange after — no separate load_memory / save_memory nodes needed.

        Usage:
            @memory.node
            async def chat(state: dict) -> dict:
                response = await llm(state["messages"])
                return {"messages": [{"role": "assistant", "content": response}]}

            graph.add_node("chat", chat)  # that's it
        """
        def decorator(fn: Callable) -> Callable:
            @functools.wraps(fn)
            async def _async(state: dict, *args, **kwargs):
                messages = list(state.get(messages_key, []))
                user_id  = state.get(user_id_key, self.user_id)
                mem      = _for_user(self, user_id)

                # Inject context into a copy of state for the LLM call
                if messages:
                    query   = messages[-1].get("content", "")
                    context = await mem.get_context(query)
                    if context:
                        state = {**state, messages_key: _inject_context(messages, context)}

                result = await fn(state, *args, **kwargs) or {}

                # Save: original messages + whatever new messages the node returned
                new_msgs = result.get(messages_key, [])
                if messages and new_msgs:
                    await mem.add(messages + new_msgs)

                return result

            @functools.wraps(fn)
            def _sync(state: dict, *args, **kwargs):
                return asyncio.run(_async(state, *args, **kwargs))

            return _async if inspect.iscoroutinefunction(fn) else _sync

        return decorator(func) if func is not None else decorator

    # ── Sync wrappers ────────────────────────────────────────────────────────

    def add_sync(self, messages: list) -> ExtractionResult:
        return asyncio.run(self.add(messages))

    def search_sync(self, query: str, limit: int = 5) -> list:
        return asyncio.run(self.search(query, limit))

    def get_context_sync(self, query: str) -> str:
        return asyncio.run(self.get_context(query))

    def get_profile_sync(self) -> UserProfile:
        return asyncio.run(self.get_profile())
