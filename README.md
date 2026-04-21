# Cortex Memory

**Universal pluggable memory layer for AI applications.**

Every AI framework reinvents memory badly — or not at all. Cortex is the missing piece: a single decorator that gives your chatbots, agents, and assistants genuine long-term memory across sessions, with no framework lock-in.

```python
from cortex import CortexMemory

memory = CortexMemory(user_id="alice", storage="local", anthropic_api_key="...")

@memory.wrap
async def chat(messages: list, user_id: str) -> str:
    return await your_llm(messages)

# That's it. Memory loads before every call, saves after — automatically.
```

---

## How it works

Cortex intercepts your LLM calls via a decorator. Before the call it retrieves relevant memories and injects them as context. After the call it extracts facts worth keeping and stores them. The raw conversation is never stored — only extracted facts like `"Alice is a Python engineer"` or `"prefers async code"`.

```
User message
     │
     ▼
get_context()  ←  semantic search over stored facts
     │
     ▼
inject into system prompt
     │
     ▼
your LLM function  (unchanged)
     │
     ▼
add()  →  LLM extracts facts  →  stored as typed records
     │
     ▼
return reply
```

---

## Installation

```bash
# Tier 1 — zero setup, local storage (start here)
pip install 'cortex-memory[local]'

# Tier 2 — self-hosted Postgres + pgvector
pip install 'cortex-memory[postgres]'

# REST API server
pip install 'cortex-memory[server]'

# MCP server (Claude Code, Cursor, any MCP client)
pip install 'cortex-memory[mcp]'
```

---

## Quickstart

```bash
export ANTHROPIC_API_KEY=sk-ant-...
python examples/01_quickstart.py
```

---

## Decorators

Two decorators cover every integration pattern.

### `@memory.wrap` — any LLM function

```python
memory = CortexMemory(user_id="alice", storage="local", anthropic_api_key="...")

@memory.wrap
async def chat(messages: list, user_id: str) -> str:
    # your existing LLM call — completely unchanged
    return await call_llm(messages)
```

Works with `async def` and `def`. The `user_id` param is optional — falls back to `memory.user_id` if not present, which makes it easy for multi-user apps to pass a different user per call.

### `@memory.node` — LangGraph nodes

One decorator replaces three nodes (`load_memory`, `chat`, `save_memory`):

```python
memory = CortexMemory(user_id="alice", storage="local", anthropic_api_key="...")

@memory.node
async def chat(state: dict) -> dict:
    response = await llm(state["messages"])
    return {"messages": [{"role": "assistant", "content": response}]}

# That's your entire graph
graph.add_node("chat", chat)
graph.set_entry_point("chat")
graph.add_edge("chat", END)
```

---

## Storage tiers

| | Tier 1: Local | Tier 2: Postgres | Tier 3: Cloud |
|---|---|---|---|
| **Install** | `pip install 'cortex-memory[local]'` | `pip install 'cortex-memory[postgres]'` | `pip install cortex-memory` |
| **Setup** | Zero | Postgres + pgvector | API key only |
| **Scale** | Single machine | Multi-user, team | Unlimited |

Switching tiers is one argument change — the API is identical:

```python
# Tier 1
CortexMemory(user_id="alice", storage="local", ...)

# Tier 2
CortexMemory(user_id="alice", storage="postgres", dsn="postgresql://...", ...)

# Tier 3
CortexMemory(user_id="alice", storage="cloud", cortex_api_key="cx-...", ...)
```

---

## Pluggable embedding providers

Embeddings are a first-class provider — not hidden inside ChromaDB.

```python
from cortex import CortexMemory, OpenAIEmbeddingProvider, BedrockEmbeddingProvider
from cortex.core.embedding import CustomHTTPEmbeddingProvider
from openai import AsyncAzureOpenAI

# Azure OpenAI embeddings
azure = AsyncAzureOpenAI(azure_endpoint="...", api_version="2024-02-01", api_key="...")
CortexMemory(..., embedding=OpenAIEmbeddingProvider(client=azure))

# AWS Bedrock embeddings (IAM, no API key)
CortexMemory(..., embedding=BedrockEmbeddingProvider(aws_region="us-east-1"))

# Cohere
CortexMemory(..., embedding="cohere", cohere_api_key="...")

# Local — onnxruntime, no API call (default for Tier 1)
CortexMemory(..., embedding="local")

# Internal HTTP API — dynamic API key (vault / token service)
CortexMemory(..., embedding=CustomHTTPEmbeddingProvider(
    url="https://embeddings.internal.company.com/v1/embed",
    dimensions=768,
    api_key=lambda: vault.get_secret("embed-api-key"),   # called fresh every request
))

# Dynamic async key + custom request/response shape
async def get_token(): return await token_service.generate(scope="embeddings")

CortexMemory(..., embedding=CustomHTTPEmbeddingProvider(
    url="https://ml-platform.company.com/embed",
    dimensions=512,
    api_key=get_token,
    build_request=lambda texts: {"sentences": texts, "model": "internal-v3"},
    parse_response=lambda r: [item["vector"] for item in r["results"]],
))
```

---

## Enterprise auth (LLM)

Pass a pre-configured client — your security team controls auth:

```python
from cortex import CortexMemory, AnthropicProvider, BedrockProvider
import anthropic

# AWS Bedrock — IAM, no API key
CortexMemory(..., llm=BedrockProvider(aws_region="us-east-1"))

# Anthropic through an internal gateway
CortexMemory(..., llm=AnthropicProvider(
    api_key=os.getenv("GATEWAY_KEY"),
    base_url="https://ai-gateway.company.com/anthropic",
))

# Pre-configured client — full control
bedrock = anthropic.AsyncAnthropicBedrock(aws_region="us-east-1")
CortexMemory(..., llm=AnthropicProvider(client=bedrock))
```

---

## Memory types

| Type | What it stores | Example |
|---|---|---|
| `identity` | Who the user is | "Alice is a Python backend engineer" |
| `preference` | How they like things | "Prefers async/await, wants detailed answers" |
| `goal` | What they're working on | "Building fraud detection with FastAPI + Redis" |
| `fact` | Important facts | "Uses Python 3.12, team of 4" |
| `episode` | Past events | "Resolved Redis pool bug on April 20" |

---

## Integrations

### LangGraph

```python
@memory.node
async def chat(state: dict) -> dict:
    response = await llm(state["messages"])
    return {"messages": [{"role": "assistant", "content": response}]}
```

### LangChain

```python
from cortex.integrations.langchain import CortexLangChainMemory
chain = ConversationChain(llm=llm, memory=CortexLangChainMemory(memory))
```

### Rasa

```python
class ActionLoadMemoryContext(Action):
    def run(self, dispatcher, tracker, domain):
        context = CortexMemory(user_id=tracker.sender_id, ...).get_context_sync(
            tracker.latest_message.get("text", "")
        )
        return [SlotSet("memory_context", context)]
```

> **Note:** `memory_context` is a facts paragraph for LLM input — never dump it raw into a response string. Pass it as a system prompt to generate a natural reply.

### REST API

```bash
cortex-server  # starts on :8765, Swagger at /docs

curl -X POST http://localhost:8765/v1/memory/ingest \
  -H "Content-Type: application/json" \
  -d '{"user_id":"alice","messages":[{"role":"user","content":"I am a Python engineer"}]}'

curl -X POST http://localhost:8765/v1/memory/context \
  -H "Content-Type: application/json" \
  -d '{"user_id":"alice","query":"How should I structure my service?"}'
```

### MCP (Claude Code, Cursor)

```json
{
  "mcpServers": {
    "cortex-memory": {
      "command": "cortex-mcp",
      "env": { "ANTHROPIC_API_KEY": "sk-ant-...", "CORTEX_STORAGE": "local" }
    }
  }
}
```

---

## Direct API

```python
# Extract and store memories from a conversation
await memory.add(messages)

# Synthesized context string — inject into system prompt
context = await memory.get_context("user's current message")

# Semantic search
results = await memory.search("technical preferences", limit=5)

# Full profile
profile = await memory.get_profile()
print(profile.summary)

# Sync wrappers (Rasa, Flask)
memory.add_sync(messages)
memory.get_context_sync(query)
```

---

## Documentation

Full docs at **http://localhost:3001** (run `npm run dev` in `docs-site/`).

- [Quickstart](docs-site/pages/quickstart.mdx)
- [How It Works](docs-site/pages/concepts.mdx)
- [Storage Tiers](docs-site/pages/tiers.mdx)
- [Enterprise Auth — LLM](docs-site/pages/enterprise-auth.mdx)
- [Enterprise Auth — Embeddings](docs-site/pages/enterprise-embedding.mdx)
- [LangGraph](docs-site/pages/integrations/langgraph.mdx)
- [LangChain](docs-site/pages/integrations/langchain.mdx)
- [Rasa](docs-site/pages/integrations/rasa.mdx)
- [API Reference](docs-site/pages/api-reference.mdx)
- [Deployment](docs-site/pages/deployment.mdx)
- [Security & Privacy](docs-site/pages/security.mdx)

---

## License

MIT
