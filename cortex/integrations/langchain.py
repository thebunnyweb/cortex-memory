from __future__ import annotations

import asyncio
from typing import Any
from ..client import CortexMemory


class CortexLangChainMemory:
    """
    LangChain-compatible memory class.
    Drop-in replacement for ConversationBufferMemory.

    Usage:
        memory = CortexMemory(user_id="alice", storage="local", anthropic_api_key="...")
        lc_memory = CortexLangChainMemory(memory)

        chain = ConversationChain(llm=llm, memory=lc_memory)
    """

    def __init__(self, memory: CortexMemory, memory_key: str = "chat_history"):
        self.memory     = memory
        self.memory_key = memory_key

    @property
    def memory_variables(self) -> list[str]:
        return [self.memory_key]

    async def load_memory_variables(self, inputs: dict[str, Any]) -> dict[str, Any]:
        query   = inputs.get("input") or inputs.get("question") or ""
        context = await self.memory.get_context(query)
        return {self.memory_key: context}

    async def save_context(
        self, inputs: dict[str, Any], outputs: dict[str, Any]
    ) -> None:
        user_input = inputs.get("input") or inputs.get("question") or ""
        ai_output  = outputs.get("output") or outputs.get("answer") or ""
        await self.memory.add([
            {"role": "user",      "content": user_input},
            {"role": "assistant", "content": ai_output},
        ])

    def clear(self) -> None:
        asyncio.run(self.memory.clear())
