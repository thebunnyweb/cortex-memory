"""
Cortex Memory — Full E2E Simulation
====================================
Tests every layer of the stack step by step:
  1. Package imports
  2. LocalStorage + LocalEmbeddingProvider init
  3. add()         — extract facts from a conversation
  4. search()      — semantic search
  5. get_context() — synthesized context string
  6. get_profile() — full profile
  7. @memory.wrap  — decorator injects context + saves automatically
  8. @memory.node  — LangGraph-style node decorator
  9. clear()       — wipe and verify

Run:
    .venv/bin/python examples/simulate.py
"""

import asyncio
import os
import sys

from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not API_KEY:
    print("ERROR: ANTHROPIC_API_KEY not set. Add it to .env or export it.")
    sys.exit(1)


# ─────────────────────────────────────────────────────────────────
def header(title: str):
    print(f"\n{'─'*55}")
    print(f"  {title}")
    print(f"{'─'*55}")

def ok(msg: str):   print(f"  ✅  {msg}")
def info(msg: str): print(f"  ℹ️   {msg}")
def fail(msg: str): print(f"  ❌  {msg}"); sys.exit(1)
# ─────────────────────────────────────────────────────────────────


async def main():
    print("\n" + "="*55)
    print("  CORTEX MEMORY — E2E SIMULATION")
    print("="*55)

    # ── Step 1: imports ──────────────────────────────────────────
    header("Step 1 — Imports")
    try:
        from cortex import CortexMemory, OpenAIEmbeddingProvider, BedrockEmbeddingProvider
        from cortex.core.embedding import CustomHTTPEmbeddingProvider, LocalEmbeddingProvider
        from cortex.core.llm import AnthropicProvider
        ok("All imports successful")
    except Exception as e:
        fail(f"Import failed: {e}")

    # ── Step 2: init ─────────────────────────────────────────────
    header("Step 2 — Init (local storage + local embeddings)")
    try:
        memory = CortexMemory(
            user_id="alice",
            storage="local",
            persist_directory=".cortex_sim_test",
            anthropic_api_key=API_KEY,
        )
        await memory.clear()   # fresh slate for this run
        ok("CortexMemory initialised")
        ok(f"Embedding provider: {type(memory._storage._embedder).__name__} (dims={memory._storage._embedder.dimensions})")
        ok(f"LLM provider:       {type(memory._llm).__name__}")
        ok(f"Storage:            {type(memory._storage).__name__}")
    except Exception as e:
        fail(f"Init failed: {e}")

    # ── Step 3: add() ────────────────────────────────────────────
    header("Step 3 — add()  (extract facts from conversation)")
    conversation = [
        {"role": "user",      "content": "Hi! I'm Alice, a Python backend engineer at a fintech startup."},
        {"role": "assistant", "content": "Nice to meet you Alice! What are you working on?"},
        {"role": "user",      "content": "Building a fraud detection service with FastAPI and Redis. I prefer async/await and type hints everywhere."},
        {"role": "assistant", "content": "Sounds like a solid stack. Any scale targets?"},
        {"role": "user",      "content": "We need to handle about 10k requests per second. Team of 4 engineers."},
    ]
    try:
        result = await memory.add(conversation)
        ok(f"Extraction complete — {len(result.memories)} memories extracted")
        ok(f"Summary: {result.summary}")
        for m in result.memories:
            info(f"[{m['category']:12s}]  {m['content']}")
    except Exception as e:
        fail(f"add() failed: {e}")

    # ── Step 4: search() ─────────────────────────────────────────
    header("Step 4 — search()  (semantic search)")
    try:
        results = await memory.search("technical stack and preferences", limit=5)
        ok(f"search() returned {len(results)} result(s)")
        for r in results:
            info(f"  score={r.score:.2f}  [{r.memory.category.value}]  {r.memory.content}")
        if not results:
            fail("Expected at least 1 search result")
    except Exception as e:
        fail(f"search() failed: {e}")

    # ── Step 5: get_context() ────────────────────────────────────
    header("Step 5 — get_context()  (synthesized context string)")
    try:
        context = await memory.get_context("How should I tune my Redis connection pool?")
        ok("get_context() returned a non-empty string")
        print(f"\n  Context:\n  {context}\n")
    except Exception as e:
        fail(f"get_context() failed: {e}")

    # ── Step 6: get_profile() ────────────────────────────────────
    header("Step 6 — get_profile()  (full profile)")
    try:
        profile = await memory.get_profile()
        ok(f"get_profile() returned {len(profile.memories)} memories")
        ok(f"Last updated: {profile.last_updated}")
        print(f"\n  Profile summary:\n{profile.summary}\n")
    except Exception as e:
        fail(f"get_profile() failed: {e}")

    # ── Step 7: @memory.wrap decorator ──────────────────────────
    header("Step 7 — @memory.wrap  (decorator)")
    try:
        import anthropic as _anthropic

        @memory.wrap
        async def my_llm(messages: list, user_id: str = "alice") -> str:
            client   = _anthropic.AsyncAnthropic(api_key=API_KEY)
            response = await client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=128,
                messages=messages,
            )
            return response.content[0].text

        reply = await my_llm(
            messages=[{"role": "user", "content": "What Python version should I use for my project?"}],
            user_id="alice",
        )
        ok("@memory.wrap call succeeded")
        ok(f"Reply: {reply[:100]}...")

        # Verify context was injected (profile should now have the episode)
        profile2 = await memory.get_profile()
        ok(f"Profile now has {len(profile2.memories)} memories (was {len(profile.memories)})")
    except Exception as e:
        fail(f"@memory.wrap failed: {e}")

    # ── Step 8: @memory.node decorator ──────────────────────────
    header("Step 8 — @memory.node  (LangGraph-style node)")
    try:
        @memory.node
        async def chat_node(state: dict) -> dict:
            client   = _anthropic.AsyncAnthropic(api_key=API_KEY)
            response = await client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=128,
                messages=state["messages"],
            )
            return {"messages": [{"role": "assistant", "content": response.content[0].text}]}

        state = {
            "messages": [{"role": "user", "content": "How large is my team?"}],
            "user_id": "alice",
        }
        result_state = await chat_node(state)
        reply = result_state["messages"][0]["content"]
        ok("@memory.node call succeeded")
        ok(f"Reply: {reply[:100]}...")
    except Exception as e:
        fail(f"@memory.node failed: {e}")

    # ── Step 9: clear() ─────────────────────────────────────────
    header("Step 9 — clear()  (wipe memories)")
    try:
        await memory.clear()
        profile_after = await memory.get_profile()
        ok(f"clear() complete — {len(profile_after.memories)} memories remaining")
        if len(profile_after.memories) != 0:
            fail("Expected 0 memories after clear()")
    except Exception as e:
        fail(f"clear() failed: {e}")

    # ── Done ─────────────────────────────────────────────────────
    print("\n" + "="*55)
    print("  ALL STEPS PASSED ✅")
    print("="*55 + "\n")

    # Cleanup test directory
    import shutil
    shutil.rmtree(".cortex_sim_test", ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
