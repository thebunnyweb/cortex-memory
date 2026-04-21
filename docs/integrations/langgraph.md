# LangGraph Integration

Add persistent memory to any LangGraph agent in three steps.

---

## Installation

```bash
pip install 'cortex-memory[local]' langgraph anthropic
```

---

## The Pattern

Memory in a LangGraph graph follows a three-node pattern:

```
      ┌─────────────────┐
      │  load_memory    │  ← retrieve context before LLM call
      └────────┬────────┘
               │
      ┌────────▼────────┐
      │      chat       │  ← your LLM node (memory injected)
      └────────┬────────┘
               │
      ┌────────▼────────┐
      │   save_memory   │  ← persist conversation after response
      └─────────────────┘
```

---

## Full Example

```python
import asyncio
import os
from typing import Annotated, TypedDict
import operator

import anthropic
from langgraph.graph import StateGraph, END

from cortex import CortexMemory
from cortex.integrations.langgraph import CortexLangGraphMemory

# ── State ─────────────────────────────────────────────────────

class ChatState(TypedDict):
    messages:       Annotated[list[dict], operator.add]
    memory_context: str
    user_id:        str

# ── Setup ─────────────────────────────────────────────────────

llm = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

memory = CortexMemory(
    user_id="alice",
    storage="local",
    anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
)
cortex = CortexLangGraphMemory(memory)

# ── Nodes ─────────────────────────────────────────────────────

async def load_memory(state: ChatState) -> dict:
    return await cortex.load_node(state)

async def chat(state: ChatState) -> dict:
    system = cortex.inject_context(
        "You are a helpful assistant. Personalize responses using the memory context.",
        state,
    )
    response = await llm.messages.create(
        model="claude-opus-4-7",
        max_tokens=512,
        system=system,
        messages=state["messages"],
    )
    return {"messages": [{"role": "assistant", "content": response.content[0].text}]}

async def save_memory(state: ChatState) -> dict:
    return await cortex.save_node(state)

# ── Graph ─────────────────────────────────────────────────────

builder = StateGraph(ChatState)
builder.add_node("load_memory", load_memory)
builder.add_node("chat",        chat)
builder.add_node("save_memory", save_memory)
builder.set_entry_point("load_memory")
builder.add_edge("load_memory", "chat")
builder.add_edge("chat",        "save_memory")
builder.add_edge("save_memory", END)

chatbot = builder.compile()

# ── Invoke ────────────────────────────────────────────────────

async def send(user_message: str) -> str:
    result = await chatbot.ainvoke({
        "messages":       [{"role": "user", "content": user_message}],
        "memory_context": "",
        "user_id":        "alice",
    })
    return result["messages"][-1]["content"]

asyncio.run(send("What's the best way to handle my Redis connection pool?"))
```

---

## Multi-user Graphs

For multi-user apps, pass `user_id` in the state and create `CortexMemory` instances per user:

```python
_memory_cache: dict[str, CortexMemory] = {}

def get_memory(user_id: str) -> CortexMemory:
    if user_id not in _memory_cache:
        _memory_cache[user_id] = CortexMemory(
            user_id=user_id,
            storage="postgres",
            dsn=os.getenv("CORTEX_POSTGRES_DSN"),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
        )
    return _memory_cache[user_id]

async def load_memory(state: ChatState) -> dict:
    m      = get_memory(state["user_id"])
    cortex = CortexLangGraphMemory(m)
    return await cortex.load_node(state)
```

---

## State Schema Requirements

Your `TypedDict` must include:

| Key | Type | Purpose |
|---|---|---|
| `messages` | `Annotated[list[dict], operator.add]` | Conversation turns |
| `memory_context` | `str` | Populated by `load_node` |
| `user_id` | `str` | Identifies the user |

---

## CortexLangGraphMemory API

```python
cortex = CortexLangGraphMemory(memory, context_key="memory_context")

# Node: retrieve memories (run before chat)
await cortex.load_node(state) → {"memory_context": "..."}

# Node: save conversation (run after chat)  
await cortex.save_node(state) → {}

# Helper: inject context into a system prompt string
cortex.inject_context(system_prompt, state) → str
```
