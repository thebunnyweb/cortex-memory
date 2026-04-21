# Deployment

---

## Running the REST API Server

```bash
# Install server dependencies
pip install 'cortex-memory[server]'

# Set environment
export ANTHROPIC_API_KEY=sk-ant-...
export CORTEX_STORAGE=local         # or postgres / cloud

# Start
cortex-server
# Server running on http://0.0.0.0:8765
# Docs at http://localhost:8765/docs
```

### Configuration

All server settings via environment variables:

```bash
CORTEX_HOST=0.0.0.0
CORTEX_PORT=8765
CORTEX_STORAGE=local                 # or postgres, cloud
CORTEX_PERSIST_DIR=.cortex_memory    # tier 1 only
CORTEX_POSTGRES_DSN=postgresql://... # tier 2 only
ANTHROPIC_API_KEY=sk-ant-...
```

---

## Docker

```dockerfile
FROM python:3.12-slim

WORKDIR /app
RUN pip install 'cortex-memory[server]'

COPY .env .

EXPOSE 8765
CMD ["cortex-server"]
```

```bash
docker build -t cortex-memory .
docker run -p 8765:8765 --env-file .env cortex-memory
```

---

## Docker Compose (with Postgres)

```yaml
version: "3.9"

services:
  cortex:
    image: cortex-memory:latest
    ports:
      - "8765:8765"
    environment:
      CORTEX_STORAGE: postgres
      CORTEX_POSTGRES_DSN: postgresql://cortex:secret@db:5432/cortex
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      OPENAI_API_KEY: ${OPENAI_API_KEY}
    depends_on:
      db:
        condition: service_healthy

  db:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_USER: cortex
      POSTGRES_PASSWORD: secret
      POSTGRES_DB: cortex
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U cortex"]
      interval: 5s
      timeout: 5s
      retries: 5

volumes:
  pgdata:
```

---

## Running the MCP Server

```bash
pip install 'cortex-memory[mcp]'
export ANTHROPIC_API_KEY=sk-ant-...

cortex-mcp
```

### Claude Code / Cursor configuration

Add to your MCP settings:

```json
{
  "mcpServers": {
    "cortex-memory": {
      "command": "cortex-mcp",
      "env": {
        "ANTHROPIC_API_KEY": "sk-ant-...",
        "CORTEX_STORAGE": "local"
      }
    }
  }
}
```

---

## Production Checklist

- [ ] Use Tier 2 (Postgres) or Tier 3 (Cloud) — not Tier 1 for multi-user production
- [ ] Set `ANTHROPIC_API_KEY` as a secret, not in code
- [ ] Put the REST API behind an auth proxy (the server has no auth by default)
- [ ] Set `CORTEX_RELOAD=false` in production
- [ ] Monitor the `cortex_memories` table size — use `DELETE` API to prune old users
- [ ] Back up your Postgres `cortex_memories` table with your standard DB backup process
