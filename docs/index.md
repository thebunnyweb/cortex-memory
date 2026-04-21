# Cortex Memory

**Universal pluggable memory layer for AI applications.**

Every AI framework reinvents memory badly — or not at all. Cortex Memory is the missing piece: a single, framework-agnostic layer that gives your chatbots, agents, and assistants genuine long-term memory across sessions.

---

## Why Cortex

| Problem | Without Cortex | With Cortex |
|---|---|---|
| Cross-session memory | Lost on every restart | Persists forever |
| Framework lock-in | Memory trapped in LangChain / Rasa | Works everywhere |
| Storage scale | In-memory or ad-hoc DB | Local → Postgres → Cloud |
| Smart retrieval | Keyword search or full dump | Semantic + synthesized |
| Deduplication | Duplicate facts accumulate | Conflict-aware merging |

---

## How It Works

```
User says something
        │
        ▼
  ┌─────────────┐     ┌──────────────────┐     ┌───────────────┐
  │  Your Bot   │────▶│  Cortex Memory   │────▶│    Storage    │
  │ (any stack) │◀────│  get_context()   │◀────│  local / pg   │
  └─────────────┘     │  add()           │     │  / cloud      │
                      └──────────────────┘     └───────────────┘
                               │
                               ▼
                      LLM extracts memories,
                      deduplicates, merges,
                      synthesizes context
```

**Two calls. That's the entire integration:**

```python
# Before the LLM call — inject memory into the system prompt
context = await memory.get_context(user_message)

# After the LLM responds — extract and store what's worth remembering
await memory.add(conversation_messages)
```

---

## Memory Types

Cortex stores five types of memory per user:

| Type | What it stores | Example |
|---|---|---|
| `identity` | Who the user is | "Alice is a Python backend engineer at a fintech startup" |
| `preference` | How they like things | "Prefers async code and detailed technical explanations" |
| `goal` | What they're working on | "Building a fraud detection service with FastAPI and Redis" |
| `fact` | Important facts they've shared | "Departing from Heathrow, prefers window seats" |
| `episode` | Significant past events | "Resolved Redis connection pool bug in session on April 20" |

---

## Tiers

| Tier | Best for | Install |
|---|---|---|
| **Local** | Prototyping, single-user apps | `pip install 'cortex-memory[local]'` |
| **Postgres** | Team deployments, multi-user | `pip install 'cortex-memory[postgres]'` |
| **Cloud** | Enterprise, zero infra | API key, no install |

---

## Quick Links

- [Quickstart](quickstart.md) — running in 5 minutes
- [Concepts](concepts.md) — memory types, extraction, retrieval
- [Tiers](tiers.md) — detailed tier comparison
- [LangGraph](integrations/langgraph.md)
- [LangChain](integrations/langchain.md)
- [Rasa](integrations/rasa.md)
- [API Reference](api-reference.md)
- [Deployment](deployment.md)
- [Security & Privacy](security.md)
