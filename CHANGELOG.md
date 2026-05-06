# Changelog

All notable changes to cortex-memory will be documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [0.1.0] — 2025-04-21

### Added
- `CortexMemory` core class with three storage tiers: local (ChromaDB), Postgres (pgvector), Cloud (HTTP)
- `@memory.wrap` decorator — wraps any LLM function with automatic memory load/save
- `@memory.node` decorator — wraps LangGraph nodes, replaces load/chat/save node pattern
- Five memory categories: `identity`, `preference`, `goal`, `fact`, `episode`
- Deduplication: similarity ≥ 0.88 updates existing memory instead of inserting duplicate
- `LocalEmbeddingProvider` — all-MiniLM-L6-v2 via onnxruntime, no API key, ~23 MB on first use
- `OpenAIEmbeddingProvider` — OpenAI and Azure OpenAI, supports static/dynamic API keys
- `CohereEmbeddingProvider` — Cohere embed models
- `BedrockEmbeddingProvider` — AWS Bedrock via IAM, no API key required
- `CustomHTTPEmbeddingProvider` — any internal HTTP embedding API with dynamic key support
- `AnthropicProvider` — Claude for extraction and synthesis, supports Azure/Bedrock/proxy
- `OpenAIProvider` — GPT-4o for extraction and synthesis
- `BedrockProvider` — shortcut for Anthropic on AWS Bedrock
- LangGraph integration (`@memory.node`)
- LangChain integration (`CortexLangChainMemory`)
- Rasa integration (custom actions)
- REST API server (`cortex-server`)
- MCP server (`cortex-mcp`) for Claude Code, Cursor, and any MCP client
- Sync wrappers (`add_sync`, `get_context_sync`, `search_sync`, `get_profile_sync`)
- Full Nextra documentation site
