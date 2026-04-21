from __future__ import annotations

from typing import Any
from ..client import CortexMemory


class CortexLangGraphMemory:
    """
    Drop-in LangGraph integration for Cortex Memory.

    Usage:
        memory = CortexMemory(user_id="alice", storage="local", anthropic_api_key="...")
        cortex = CortexLangGraphMemory(memory)

        graph.add_node("load_memory", cortex.load_node)
        graph.add_node("save_memory", cortex.save_node)
        graph.set_entry_point("load_memory")
        graph.add_edge("load_memory", "chat")
        graph.add_edge("chat", "save_memory")
    """

    def __init__(self, memory: CortexMemory, context_key: str = "memory_context"):
        self.memory      = memory
        self.context_key = context_key

    async def load_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Graph node: fetch relevant memories before the LLM call."""
        messages = state.get("messages", [])
        query    = messages[-1]["content"] if messages else ""
        context  = await self.memory.get_context(query)
        return {self.context_key: context}

    async def save_node(self, state: dict[str, Any]) -> dict[str, Any]:
        """Graph node: persist conversation to memory after the LLM response."""
        messages = state.get("messages", [])
        if messages:
            await self.memory.add(messages)
        return {}

    def inject_context(self, system_prompt: str, state: dict[str, Any]) -> str:
        """Prepend memory context to a system prompt string."""
        context = state.get(self.context_key, "")
        if not context:
            return system_prompt
        return (
            f"{system_prompt}\n\n"
            f"--- Memory context about this user ---\n{context}\n"
            f"---"
        )
