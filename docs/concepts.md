# Concepts

Understanding how Cortex Memory works internally.

---

## Memory vs. Context Window

The context window is what the LLM sees right now. Memory is what it knows about the user across all past sessions.

```
Session 1    Session 2    Session 3    Session 4
    │            │            │            │
    └────────────┴────────────┴─────────┐  │
                                        ▼  │
                                   Cortex Memory
                                   (persistent)
                                        │
                              synthesized context
                                        │
                                        ▼
                              injected into prompt
                                for Session 4
```

---

## Memory Categories

Every piece of stored information is tagged with one of five categories. This allows targeted retrieval and profiling.

### `identity`
Stable facts about who the user is.

> "Alice is a Python backend engineer at a fintech startup in London."

### `preference`
How the user likes to work or communicate.

> "Prefers async/await over threading. Wants detailed technical answers, not simplified ones."

### `goal`
What the user is trying to achieve. These evolve over time.

> "Building a fraud detection service. Currently focused on reducing false positives."

### `fact`
Important facts that don't fit other categories.

> "Uses Python 3.12. Team size is 4. Deploying to AWS EKS."

### `episode`
Significant events or outcomes from past conversations.

> "Resolved Redis connection pool exhaustion issue on April 20 by setting max_connections=50."

---

## Extraction

When you call `memory.add(messages)`, Cortex sends the conversation to an LLM with a structured extraction prompt. The LLM identifies what's worth remembering and returns a typed list.

Key design decisions:
- **Tool use / structured output** — extraction always returns JSON; no regex parsing
- **Confidence scoring** — each memory gets a 0–1 confidence score
- **Only useful things** — the prompt explicitly filters small talk and temporary states

```
Conversation (raw) ──▶ LLM extraction ──▶ Memory list (typed, scored)
                                                  │
                                                  ▼
                                      Deduplication check
                                      (similarity threshold 0.88)
                                          │         │
                                     New fact    Similar fact exists
                                          │         │
                                        ADD       UPDATE
                                       (insert) (merge confidence)
```

---

## Deduplication & Merging

Before inserting a new memory, Cortex checks for semantically similar existing memories (cosine similarity ≥ 0.88).

- **Match found** → update content + merge confidence: `(old + new) / 2 + 0.05`
- **No match** → insert as new memory

This prevents memory bloat and strengthens confidence when the same fact is observed repeatedly.

---

## Retrieval

`memory.get_context(query)` does three things:

1. **Semantic search** — embed the query, find the most similar memories (cosine similarity)
2. **Relevance filter** — keep results above score threshold 0.3
3. **Synthesis** — if 3+ results, use the LLM to synthesize them into a coherent 2–3 sentence context paragraph

The synthesis step is the key differentiator. Instead of dumping a list of facts into the prompt, Cortex produces a natural paragraph tuned to the specific query — shorter, more relevant, and better for the LLM to use.

---

## Storage Backends

All three tiers implement the same `BaseStorage` interface:

```python
class BaseStorage(ABC):
    async def add(memory)          → None
    async def update(memory)       → None
    async def search(user_id, query, limit) → list[MemorySearchResult]
    async def get_profile(user_id) → UserProfile
    async def find_similar(user_id, content, threshold) → Memory | None
    async def delete(user_id)      → None
```

You can bring your own storage by subclassing `BaseStorage` and passing the instance directly to `CortexMemory`.

---

## Async-First Design

All core operations are `async`. For synchronous codebases (Rasa actions, Flask routes), sync wrappers are provided:

```python
memory.add_sync(messages)
memory.get_context_sync(query)
memory.search_sync(query)
memory.get_profile_sync()
```

These use `asyncio.run()` internally and are safe to call from synchronous code.
