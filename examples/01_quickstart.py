"""
Cortex Memory — Quickstart
==========================

Shows both the direct API and the @memory.wrap decorator.

Setup:
    pip install 'cortex-memory[local]'
    export ANTHROPIC_API_KEY=sk-ant-...

Run:
    python examples/01_quickstart.py
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from cortex import CortexMemory

memory = CortexMemory(
    user_id="alice",
    storage="local",
    anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
)


# ── Option A: decorator (zero integration work) ────────────────────────────────

@memory.wrap
async def my_llm(messages: list, user_id: str = "alice") -> str:
    """Any LLM function. Memory loads before, saves after — automatically."""
    import anthropic
    client   = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    response = await client.messages.create(
        model="claude-opus-4-7",
        max_tokens=256,
        messages=messages,
    )
    return response.content[0].text


async def main():
    await memory.clear()

    print("=" * 55)
    print("  CORTEX MEMORY  —  QUICKSTART DEMO")
    print("=" * 55)

    # ── Part 1: decorator usage ───────────────────────────────
    print("\n[Decorator]  @memory.wrap — just call your function normally\n")

    reply = await my_llm(
        messages=[{"role": "user", "content": "Hi! I'm Alice, Python backend engineer at a fintech startup. I love async/await."}],
        user_id="alice",
    )
    print(f"  Bot: {reply}\n")

    reply = await my_llm(
        messages=[{"role": "user", "content": "I'm building a fraud detection service with FastAPI and Redis."}],
        user_id="alice",
    )
    print(f"  Bot: {reply}\n")

    # ── Part 2: direct API ────────────────────────────────────
    print("[Direct API]  get_context / search / get_profile\n")

    context = await memory.get_context("How do I tune my Redis connection pool?")
    print(f"  Context injected for next prompt:\n  {context}\n")

    results = await memory.search("technical preferences", limit=3)
    print("  Search results:")
    for r in results:
        print(f"    [{r.memory.category.value:12s}]  {r.memory.content}  ({r.score:.2f})")

    print("\n  Full profile:")
    profile = await memory.get_profile()
    print(profile.summary)
    print("=" * 55)


if __name__ == "__main__":
    asyncio.run(main())
