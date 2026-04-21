from __future__ import annotations

import os

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    raise ImportError("Run: pip install 'cortex-memory[mcp]'")

from ..client import CortexMemory

mcp = FastMCP(
    "Cortex Memory",
    instructions=(
        "Persistent, cross-session memory for AI conversations. "
        "Call cortex_remember after learning something important about a user. "
        "Call cortex_recall before responding to retrieve relevant context."
    ),
)

_clients: dict[str, CortexMemory] = {}


def _get(user_id: str) -> CortexMemory:
    if user_id not in _clients:
        _clients[user_id] = CortexMemory(
            user_id=user_id,
            storage=os.getenv("CORTEX_STORAGE", "local"),  # type: ignore[arg-type]
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            persist_directory=os.getenv("CORTEX_PERSIST_DIR", ".cortex_memory"),
        )
    return _clients[user_id]


@mcp.tool()
async def cortex_remember(user_id: str, messages: list[dict]) -> str:
    """
    Save memories extracted from a conversation.

    Args:
        user_id:  Unique identifier for the user (e.g. email or UUID)
        messages: Conversation turns as [{role, content}]
    """
    client = _get(user_id)
    result = await client.add(messages)  # type: ignore[arg-type]
    return f"Saved {len(result.memories)} memories. Summary: {result.summary}"


@mcp.tool()
async def cortex_recall(user_id: str, query: str) -> str:
    """
    Retrieve synthesized memory context relevant to the current message.

    Args:
        user_id: Unique identifier for the user
        query:   The user's current message or topic
    """
    client  = _get(user_id)
    context = await client.get_context(query)
    return context or "No relevant memories found."


@mcp.tool()
async def cortex_profile(user_id: str) -> str:
    """
    Get the full structured memory profile for a user.

    Args:
        user_id: Unique identifier for the user
    """
    client  = _get(user_id)
    profile = await client.get_profile()
    return profile.summary


def run():
    mcp.run()


if __name__ == "__main__":
    run()
