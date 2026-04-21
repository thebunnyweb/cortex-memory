# Quickstart

Get Cortex Memory running in under 5 minutes.

---

## 1. Install

```bash
pip install 'cortex-memory[local]'
```

This installs the Tier 1 (local) bundle: ChromaDB for storage and the Anthropic SDK for LLM inference.

---

## 2. Set your API key

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Or create a `.env` file (copy from `.env.example`):

```
ANTHROPIC_API_KEY=sk-ant-...
```

---

## 3. Add memory to a conversation

```python
import asyncio
from cortex import CortexMemory

async def main():
    memory = CortexMemory(
        user_id="alice",
        storage="local",
        anthropic_api_key="sk-ant-...",
    )

    # Session 1: user tells us about themselves
    await memory.add([
        {"role": "user",      "content": "I'm Alice, a Python engineer. I love async code."},
        {"role": "assistant", "content": "Nice! What are you building?"},
        {"role": "user",      "content": "A fraud detection API with FastAPI and Redis."},
    ])

    # Session 2 (or 2 minutes later): retrieve context
    context = await memory.get_context("How do I structure my Redis client?")
    print(context)
    # → "Alice is a Python backend engineer building a fraud detection service
    #    with FastAPI and Redis. She prefers async code."

asyncio.run(main())
```

---

## 4. Run the included example

```bash
python examples/01_quickstart.py
```

Expected output:

```
=======================================================
  CORTEX MEMORY  —  QUICKSTART DEMO
=======================================================

[Session 1]  Alice introduces herself...
  Extracted 4 memories
  Summary: Alice is a Python backend engineer building a fraud detection service

[Session 2]  A new session starts...
  Context injected into system prompt:

    Alice is a Python backend engineer at a fintech startup building a fraud
    detection service with FastAPI and Redis. She prefers async/await patterns
    and detailed technical explanations.

[Search]  'technical preferences'
  [preference  ]  Prefers detailed technical explanations  (score: 0.87)
  [preference  ]  Always uses async/await  (score: 0.81)
  [goal        ]  Building fraud detection service with FastAPI and Redis  (score: 0.63)

[Profile]  Everything remembered about Alice:
Identity:
  - Alice is a Python backend engineer at a fintech startup
Preference:
  - Prefers detailed technical explanations over simplified summaries
  - Always uses async/await patterns
Goal:
  - Building a fraud detection service using FastAPI and Redis
```

---

## 5. Try the LangGraph chatbot

```bash
pip install langgraph
python examples/02_langgraph_chatbot.py
```

This runs a full chatbot where memory is automatically loaded before every response and saved after — no extra code needed in your bot logic.

---

## Next steps

- [LangGraph integration](integrations/langgraph.md) — full graph setup guide
- [Rasa integration](integrations/rasa.md) — drop-in custom actions
- [Tiers](tiers.md) — scale from local to cloud
- [API Reference](api-reference.md) — all methods and options
