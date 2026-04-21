"""
Cortex Memory — LangGraph Chatbot with @memory.node decorator
==============================================================

One decorator replaces three nodes (load_memory, chat, save_memory).
Memory is fully automatic — no plumbing needed.

Setup:
    pip install 'cortex-memory[local]' langgraph anthropic
    export ANTHROPIC_API_KEY=sk-ant-...

Run:
    python examples/02_langgraph_chatbot.py
"""
import asyncio
import os
from typing import Annotated, TypedDict
import operator

import anthropic
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

load_dotenv()

from cortex import CortexMemory


# ── State ─────────────────────────────────────────────────────────────────────

class ChatState(TypedDict):
    messages: Annotated[list[dict], operator.add]
    user_id:  str


# ── Setup ─────────────────────────────────────────────────────────────────────

llm    = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
memory = CortexMemory(
    user_id="bob",
    storage="local",
    anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
)


# ── The only node — memory is fully automatic via @memory.node ────────────────

@memory.node
async def chat(state: ChatState) -> dict:
    response = await llm.messages.create(
        model="claude-opus-4-7",
        max_tokens=512,
        messages=state["messages"],
    )
    return {"messages": [{"role": "assistant", "content": response.content[0].text}]}


# ── Graph — just one node, no memory boilerplate ──────────────────────────────

builder = StateGraph(ChatState)
builder.add_node("chat", chat)
builder.set_entry_point("chat")
builder.add_edge("chat", END)
chatbot = builder.compile()


# ── Helper ────────────────────────────────────────────────────────────────────

async def send(user_message: str) -> str:
    result = await chatbot.ainvoke({
        "messages": [{"role": "user", "content": user_message}],
        "user_id":  "bob",
    })
    return result["messages"][-1]["content"]


# ── Demo ──────────────────────────────────────────────────────────────────────

async def main():
    print("=" * 60)
    print("  CORTEX MEMORY  —  LANGGRAPH + @memory.node DEMO")
    print("=" * 60)

    await memory.clear()

    print("\n[Phase 1]  Building memory through conversation...\n")
    for msg in [
        "Hi, I'm Bob — ML engineer, specialising in PyTorch.",
        "I'm building a recommendation engine for e-commerce. Cold-start is my main challenge.",
        "I always write type-annotated Python and prefer concise answers with code examples.",
    ]:
        print(f"  User:  {msg}")
        print(f"  Bot:   {await send(msg)}\n")

    print("[Phase 2]  New session — memory is recalled...\n")
    for question in [
        "What framework should I use for my current project?",
        "Quick code snippet for handling cold-start?",
    ]:
        print(f"  User:  {question}")
        print(f"  Bot:   {await send(question)}\n")

    print("[Memory]  What was retained about Bob:")
    profile = await memory.get_profile()
    print(profile.summary)
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
